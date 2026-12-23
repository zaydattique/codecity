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
    """Loft measured section drawings, then fit glazing and coachwork."""
    import math

    from gullyshift.coachwork import DRAWINGS

    k = appearance.body
    drawing = DRAWINGS[k]
    spec = DIMENSIONS[k]
    half_length, w, h = spec.length / 2 - 0.37, spec.width / 2, spec.height
    paint = appearance.color
    rubber = (19, 22, 25)
    chrome = (174, 182, 184)
    smoked = (37, 57, 68)
    face = mesh.face

    # Shape-preserving cubic Hermite interpolation. Limit tangent at a shoulder
    # maximum to avoid overshooting each drawing's measured envelope.
    stations = drawing.sections

    def derivative(i, axis):
        def slope(j):
            a, b = stations[j : j + 2]
            return (b[axis] - a[axis]) / (b[0] - a[0])

        if i == 0 or i == len(stations) - 1:
            return slope(0 if i == 0 else i - 1)
        left, r = slope(i - 1), slope(i)
        return 0 if left * r <= 0 else 2 * left * r / (left + r)

    slopes = [[derivative(i, j) for j in range(1, 4)] for i in range(len(stations))]

    def section(t):
        for j, (a, b) in enumerate(zip(stations, stations[1:], strict=False)):
            if t <= b[0] + 1e-6:
                f = (t - a[0]) / (b[0] - a[0])
                return tuple(
                    a[i]
                    + f * f * (3 - 2 * f) * (b[i] - a[i])
                    + (b[0] - a[0])
                    * f
                    * (1 - f)
                    * ((1 - f) * slopes[j][i - 1] - f * slopes[j + 1][i - 1])
                    for i in range(1, 4)
                )
        raise ValueError(t)

    def strip(row, next_row, color=paint, material=2):
        for i in range(len(row) - 1):
            face((row[i], next_row[i], next_row[i + 1], row[i + 1]), color, material)

    def curve(points, width, color=chrome, mat=8, axis=2):
        strip(
            points,
            [tuple(val + width * (j == axis) for j, val in enumerate(p)) for p in points],
            color,
            mat,
        )

    def ellipsoid(c, r, color, mat):
        rows = []
        for i in range(7):
            a = math.pi * (i + 0.025) / 6.05
            rows.append(
                [
                    (
                        c[0] + r[0] * math.sin(a) * math.cos(j * math.pi / 6),
                        c[1] + r[1] * math.sin(a) * math.sin(j * math.pi / 6),
                        c[2] + r[2] * math.cos(a),
                    )
                    for j in range(13)
                ]
            )
        for a, b in zip(rows, rows[1:], strict=False):
            strip(a, b, color, mat)

    # Arches and pressed character lines.
    positions = {x[0] for x in drawing.sections}
    for a, b in zip(stations, stations[1:], strict=False):
        positions.update(a[0] + (b[0] - a[0]) * i / 6 for i in range(1, 6))
    axle = spec.wheelbase / 2
    rad = spec.radius + 0.39
    for direction in (-1, 1):
        positions.update(
            (direction * axle + rad * math.cos(i * math.pi / 16)) / half_length for i in range(17)
        )
        positions.update((direction * axle + side * (rad + 0.09)) / half_length for side in (-1, 1))
    positions = sorted(t for t in positions if -1 <= t <= 1)

    def ring(t):
        x = t * half_length
        width, top, crown = section(t)
        width *= w
        top *= h
        a = abs(abs(x) - axle)
        low = spec.radius + math.sqrt(max(0, rad**2 - a * a)) if a <= rad + 0.01 else 1.55
        low = min(top - 0.55, low)

        def flank(s):
            return [
                (x, s * width * u, low + (top - low) * v)
                for u, v in (
                    (0.87, 0),
                    (0.975, 0.028),
                    (0.998, 0.11),
                    (0.983, 0.26),
                    (1, 0.71),
                    (1.005, 0.81),
                    (0.98, 0.92),
                    (0.90, 1),
                )
            ] + [
                (x, s * width * u, top + crown * h * (1 - (u / 0.9) ** 2))
                for u in (0.78, 0.68, 0.5, 0.28)
            ]

        return flank(-1) + [(x, 0, top + crown * h)] + flank(1)[::-1]

    rings = [ring(t) for t in positions]
    for a, b in zip(rings, rings[1:], strict=False):
        strip(a, b)
        face((a[0], b[0], b[-1], a[-1]), rubber)
    for s, row in ((-1, rings[0]), (1, rings[-1])):
        face(row, paint, 2)
        mesh.box(-axle + rad, s * w - 0.12, 1.48, 2 * (axle - rad), 0.24, 0.45, paint, 2)
        for x in (-axle, axle):
            arc = [
                (
                    x + rad * math.cos(i * math.pi / 20),
                    s * section((x + rad * math.cos(i * math.pi / 20)) / half_length)[0] * w,
                    spec.radius + rad * math.sin(i * math.pi / 20),
                )
                for i in range(21)
            ]
            curve(arc, 0.13, paint, 2)
            strip(arc, [(a, b * 0.82, z - 0.16) for a, b, z in arc], rubber, 0)
    rear, r0, apex, r1, front = drawing.roof

    def glass(u, v, back):
        t, b = (rear, r0) if back else (front, r1)
        sw, sz, sc = section(t)
        crown = 1 - u * u
        x = (t + (b - t) * v) * half_length + (-1 if back else 1) * crown * (
            0.35 + 0.52 * math.sin(v * math.pi)
        )
        y = u * w * ((1 - v) * sw * 0.9 + v * drawing.tumblehome)
        z = (
            (1 - v) * h * (sz + sc * crown)
            + v * (h - 0.37 - 0.49 * u * u)
            + 0.17 * math.sin(v * math.pi)
        )
        return x, y, z

    # Follow the pressed crown from windscreen to grille. Clearance is
    # measured from the same loft as the bonnet, including its rounded corners.
    for side_sign in (-1, 1):
        seam = []
        for i in range(21):
            t = front + (1 - front) * i / 20
            breadth, shoulder, crown = section(t)
            u = (0.74, 0.78, 0.71, 0.82, 0.77, 0.69)[k] - 0.08 * (i / 20) ** 2
            seam.append(
                (
                    t * half_length,
                    side_sign * breadth * u * w,
                    (shoulder + crown * (1 - (u / 0.9) ** 2)) * h + 0.035,
                )
            )
        curve(seam, 0.067, (54, 45, 39), 0, 1)
    # Dashboard and head restraints under tinted windows, emitted last for blending below.
    mesh.box(front * half_length - 2, -w * 0.75, h * 0.55, 2, w * 1.5, h * 0.08, rubber)
    for s in (-1, 1):
        for x in (-0.4 * half_length, 0.02 * half_length):
            ellipsoid((x, s * w * 0.43, h * 0.665), (1.35, 2.54, h * 0.135), (45, 41, 39), 0)
            ellipsoid(
                (x, s * w * 0.43, h * (0.766 if x < 0 else 0.811)),
                (0.78, 1.14, 0.80),
                (31, 29, 29),
                0,
            )
    glazing = []
    for back in (True, False):
        for i in range(16):
            for j in range(6):
                pts = [
                    glass(a / 8 - 1, b / 6, back)
                    for a, b in ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))
                ]
                if i in (0, 15):
                    face(pts, paint, 2)
                else:
                    glazing.append(pts)
        if back:
            for j in range(1, 10):
                curve(
                    [
                        (x - 0.036, y, z + 0.01)
                        for x, y, z in [glass(i / 8, j / 11, True) for i in range(-7, 8)]
                    ],
                    0.027,
                    (67, 62, 50),
                    0,
                )
        else:
            for i in (-0.76, 0.01):
                curve(
                    [
                        (x + 0.05, y, z + 0.025)
                        for x, y, z in [
                            glass(i + j * 0.085, 0.06 + j * 0.009, False) for j in range(9)
                        ]
                    ],
                    0.104,
                    rubber,
                    0,
                )
    for s in (-1, 1):

        def side(u, v, s=s):
            a = glass(s, v, True)
            b = glass(s, v, False)
            return (
                a[0] + (b[0] - a[0]) * u,
                a[1] + (b[1] - a[1]) * u + s * 0.25 * math.sin(u * math.pi),
                a[2] + (b[2] - a[2]) * u + 0.38 * math.sin(u * math.pi),
            )

        for lo, hi, mat in (
            (0, 0.096, 2),
            (0.096, 0.445, 7),
            (0.445, 0.504, 0),
            (0.504, 0.952, 7),
            (0.952, 1, 2),
        ):
            for a, b in ((0, 0.07), (0.07, 0.936), (0.936, 1)):
                pts = [side(lo, a), side(hi, a), side(hi, b), side(lo, b)]
                if a == 0.07 and mat == 7:
                    glazing.append(pts)
                else:
                    face(pts, paint if mat == 2 else rubber, 2 if mat == 2 else 0)
        curve([side(i / 12, 0) for i in range(13)], 0.115)
        # Door reveals track the window pillars on each individual wheelbase.
        for t in (rear + 0.12 * (front - rear), rear + 0.474 * (front - rear), front - 0.065):
            sw, sz, _ = section(t)
            x = t * half_length
            curve(
                [
                    (x - 0.4, s * sw * w * 1.012, 2),
                    (x, s * sw * w * 1.016, h * sz * 0.81),
                    (x, s * sw * w * 0.995, h * sz * 0.976),
                ],
                0.085,
                (77, 52, 42),
                0,
                0,
            )
            if t < front - 0.1:
                mesh.box(x + 0.64, s * sw * w - 0.21, h * sz - 1.08, 1.55, 0.42, 0.34, chrome, 8)
        x, y, z = side(0.89, 0.17)
        mesh.box(
            x - 0.4, min(y, s * (w + 0.57)), z - 0.35, 0.64, abs(y - s * (w + 0.57)), 0.38, rubber
        )
        ellipsoid((x, s * (w + 0.68), z + 0.16), (0.84, 1.21, 0.57), paint, 2)
        ellipsoid((x - 0.54, s * (w + 0.68), z + 0.18), (0.33, 1, 0.41), smoked, 3)

    def roof(u, t):
        f = (t - r0) / (r1 - r0)
        return (
            t * half_length + (0.35 * (2 * f - 1)) * (1 - u * u),
            u * (w * drawing.tumblehome + 0.25 * math.sin(f * math.pi)),
            h - 0.49 * u * u - 0.37 * ((t - apex) / (apex - r0 if t < apex else r1 - apex)) ** 2,
        )

    for i in range(12):
        u = i / 6 - 1
        row = [roof(u, r0 + (r1 - r0) * j / 10) for j in range(11)]
        strip(
            row,
            [roof(u + 1 / 6, r0 + (r1 - r0) * j / 10) for j in range(11)],
            chrome if appearance.decal == 1 and i in (3, 8) else paint,
        )
    # Radiused bumper, inset valance and brightwork, projected around each corner.
    for end in (-1, 1):

        def fascia(u, z, d=0, end=end):
            edge = section(end)[0]
            t = 1
            if abs(u) > edge:
                for a, b in zip(positions, positions[1:], strict=False):
                    if end * a > 0 and (section(a)[0] - abs(u)) * (section(b)[0] - abs(u)) <= 0:
                        t = abs(
                            a + (b - a) * (abs(u) - section(a)[0]) / (section(b)[0] - section(a)[0])
                        )
                        if end < 0:
                            break
            return (end * (t * half_length + d - 0.25 * min(1, (u / edge) ** 2)), u * w, z * h)

        def band(lo, hi, z0, z1, d0, d1, color, mat, end=end, fascia=fascia):
            strip(
                [fascia(lo + (hi - lo) * i / 24, z0, d0) for i in range(25)],
                [fascia(lo + (hi - lo) * i / 24, z1, d1) for i in range(25)],
                color,
                mat,
            )

        for z0, z1, d0, d1, col, mat in (
            (0.094, 0.129, 0.01, 0.28, rubber, 0),
            (0.129, 0.19, 0.28, 0.33, paint, 2),
            (0.19, 0.294, 0.33, 0.31, paint, 2),
            (0.294, 0.321, 0.31, 0.006, paint, 2),
            (0.321, 0.33, 0.006, 0.02, rubber, 0),
        ):
            band(-0.951, 0.951, z0, z1, d0, d1, col, mat)
        if end > 0:
            span = (0.29, 0.38, 0.34, 0.462, 0.315, 0.292)[k]
            for i in range(-5, 6):
                band(i * 0.096 - 0.009, i * 0.096 + 0.009, 0.15, 0.26, 0.41, 0.41, (69, 71, 69), 0)
            band(-span, span, 0.31, 0.45, 0.32, 0.28, rubber, 0)
            band(-0.59, 0.59, 0.148, 0.264, 0.39, 0.39, rubber, 0)
            for j in range(5):
                z = 0.31 + j * 0.031
                band(-span, span, z, z + 0.009, 0.34, 0.34, chrome, 8)
        else:
            # Sculpted lower valance, inset diffuser and vertical ribs.
            skirt = (0.47, 0.53, 0.56, 0.68, 0.72, 0.64)[k]
            band(-skirt, skirt, 0.095, 0.157, 0.29, 0.39, rubber, 0)
            band(-skirt, skirt, 0.157, 0.164, 0.39, 0.35, chrome if k >= 4 else rubber, 8)
            for divider in (-0.42, -0.25, 0, 0.25, 0.42):
                band(divider - 0.012, divider + 0.012, 0.083, 0.15, 0.43, 0.45, (44, 42, 40), 0)
            lip = section(-1)[1] + 0.01
            band(-0.78, 0.78, lip - 0.017, lip, 0.35, 0.19, paint, 2)
            band(-0.58, 0.58, lip - 0.036, lip - 0.025, 0.36, 0.34, chrome, 8)
            band(-0.31, 0.31, 0.437, 0.45, 0.36, 0.49, paint, 2)
            band(-0.31, 0.31, 0.421, 0.437, 0.35, 0.49, rubber, 0)
            band(-0.31, 0.31, 0.274, 0.44, 0.35, 0.32, (48, 42, 37), 0)
            band(-0.239, 0.239, 0.298, 0.408, 0.376, 0.358, (229, 226, 200), 0)
            for i, digit in enumerate(("660", "100", "998", "070", "100", "120")[k]):
                for j, bits in enumerate(
                    {
                        "0": "75557",
                        "1": "26227",
                        "2": "71747",
                        "6": "74757",
                        "7": "71111",
                        "8": "75757",
                        "9": "75717",
                    }[digit]
                ):
                    for bit in range(3):
                        if int(bits) & (4 >> bit):
                            u = (i - 1) * 0.105 + (bit - 1) * 0.026
                            z = 0.379 - j * 0.016
                            face(
                                [
                                    fascia(u + a, z + b, 0.40)
                                    for a, b in ((0, 0), (0.0265, 0), (0.0265, 0.0165), (0, 0.0165))
                                ],
                                rubber,
                            )
            for s in (-1, 1):
                band(0.58 * s, 0.78 * s, 0.172, 0.203, 0.39, 0.39, (131, 16, 12), 4)
                if s == 1 or k >= 4:
                    for r, d, color in ((0.56, 0.29, chrome), (0.424, 0.31, rubber)):
                        face(
                            [
                                (
                                    -half_length - d,
                                    s * w * 0.643 + r * math.cos(i * math.pi / 9),
                                    1.45 + 0.68 * r * math.sin(i * math.pi / 9),
                                )
                                for i in range(18)
                            ],
                            color,
                            8,
                        )
        for s in (-1, 1):
            shape = drawing.tail if end < 0 else drawing.head
            cy = sum(y for y, z in shape) / len(shape)
            cz = sum(z for y, z in shape) / len(shape)
            rings = []
            # Recess the reflector behind a rolled bezel and clear outer lens.
            rounded = []
            for i, a in enumerate(shape):
                for b in (shape[i - 1], shape[(i + 1) % len(shape)]):
                    rounded.append(tuple(0.89 * v + 0.11 * t for v, t in zip(a, b, strict=True)))
            shape = rounded
            for scale, depth in ((1.08, 0.05), (1, 0.40), (0.86, 0.44), (0.65, 0.365)):
                rings.append(
                    [
                        fascia(s * (cy + (y - cy) * scale), cz + (z - cz) * scale, depth)
                        for y, z in (*shape, shape[0])
                    ]
                )
            strip(rings[0], rings[1], rubber, 0)
            strip(rings[1], rings[2], (125, 9, 19) if end < 0 else chrome, 8)
            strip(rings[2], rings[3], (254, 32, 19) if end < 0 else (238, 242, 230), 4)
            face(rings[-1][:-1], (79, 8, 13) if end < 0 else rubber)
            for off in (-0.061, 0.061):
                if k == 1 and end < 0:
                    off *= 0.5
                face(
                    [
                        fascia(
                            s * (cy + off + 0.048 * math.cos(i * math.pi / 7)),
                            cz + 0.029 * math.sin(i * math.pi / 7),
                            0.425,
                        )
                        for i in range(14)
                    ],
                    (238, 212, 183) if end > 0 or off < 0 else (245, 40, 12),
                    16 if end < 0 and off < 0 else 4,
                )
            glazing.append(
                [fascia(s * (cy + (y - cy) * 0.94), cz + (z - cz) * 0.94, 0.474) for y, z in shape]
            )
    if appearance.decal == 2:
        for s in (-1, 1):
            face(
                [
                    (x * half_length, s * w * 1.006, z * h)
                    for x, z in ((-0.418, 0.45), (0.4, 0.22), (0.38, 0.28), (-0.41, 0.49))
                ],
                chrome,
                8,
            )
    for points in glazing:
        face(points, smoked, 7)
    return mesh
