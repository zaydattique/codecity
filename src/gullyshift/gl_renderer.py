"""Direct OpenGL world presentation. No game simulation or per-frame framebuffer reads."""

import math
import random
import time
from array import array
from collections import OrderedDict
from dataclasses import replace

import moderngl
import pygame
from pygame import Vector2

from gullyshift import meshpack
from gullyshift.avenue import Planting, streetscape
from gullyshift.city_scene import (
    SIGN_LABELS,
    THEMES,
    make_scene,
    place,
    road_signs,
    waterside_strips,
)
from gullyshift.config import HIGH
from gullyshift.diagnostics import logger, require_hardware
from gullyshift.garage import Appearance
from gullyshift.materials import FRAGMENT, RESOLVE, VERTEX
from gullyshift.resources import resource_root
from gullyshift.studio_art import image_sprite, scenery_faces
from gullyshift.track import visual_path
from gullyshift.vehicle_geometry import DIMENSIONS

OVERLAY_VERTEX = """
#version 330
in vec2 p;
out vec2 uv;
void main() { gl_Position=vec4(p,0.,1.); uv=p*.5+.5; }
"""
OVERLAY_FRAGMENT = """
#version 330
uniform sampler2D image;
in vec2 uv;
out vec4 color;
void main() { color=texture(image,vec2(uv.x,1.-uv.y)); }
"""

SKY_FRAGMENT = """
#version 330
in vec2 uv;
uniform vec3 horizon;
uniform float night, wet, angle;
out vec4 color;
float hash(vec2 p) { return fract(sin(dot(p,vec2(123.4,456.7)))*43758.5453); }
float noise(vec2 p) {
    vec2 i=floor(p), f=fract(p); f=f*f*(3.-2.*f);
    return mix(mix(hash(i),hash(i+vec2(1,0)),f.x),
               mix(hash(i+vec2(0,1)),hash(i+1.),f.x),f.y);
}
void main(){
    vec3 upper=mix(vec3(.26,.48,.69),vec3(.025,.045,.095),night);
    upper=mix(upper,vec3(.26,.34,.40),wet*.7);
    vec3 sky=mix(horizon,upper,smoothstep(.28,1.,uv.y));
    float az=angle+atan((uv.x-.5)*1.55);vec2 p=vec2(cos(az)*5.+sin(az)*3.,uv.y*6.);
    float cloud=noise(p)*.52+noise(p*2.2)*.30+noise(p*5.)*.18;
    sky=mix(sky,mix(vec3(.84,.83,.77),vec3(.12,.16,.23),night),
            smoothstep(.52,.82,cloud)*smoothstep(.3,.8,uv.y)*.66);
    float sun=length(vec2(2.*sin((az+2.181)*.5),uv.y-.90));
    sky+=vec3(.27,.19,.09)*(1.-smoothstep(.025,.25,sun))*(1.-night)*(1.-wet);
    color=vec4(sky,1.);
}
"""


def normal(points):
    a, b, c = [pygame.Vector3(point) for point in points[:3]]
    cross = (b - a).cross(c - a)
    return tuple(cross.normalize()) if cross.length_squared() > 1e-8 else (0, 0, 1)


class Mesh:
    """Indexed, immutable geometry uploaded once per scene/vehicle appearance."""

    def __init__(self):
        self.vertices = array("f")
        self.indices = array("I")

    def face(self, points, color, material=0, uv=None):
        points = tuple(points)
        if len(points) < 3:
            return
        start = len(self.vertices) // 12
        n = normal(points)
        for i, p in enumerate(points):
            tex = uv[i] if uv else (p[0] / 32, p[1] / 32)
            self.vertices.extend((*p, *n, *(c / 255 for c in color), *tex, material))
        for i in range(1, len(points) - 1):
            self.indices.extend((start, start + i, start + i + 1))

    def plane(self, points, color, z, material=0):
        self.face([(p.x, p.y, z) for p in points], color, material)

    def box(self, x, y, z, w, length, h, color, material=0):
        a, b, c, d = (x, y, z), (x + w, y, z), (x + w, y + length, z), (x, y + length, z)
        e, f, g, j = [(p[0], p[1], p[2] + h) for p in (a, b, c, d)]
        for pts in ((a, b, f, e), (b, c, g, f), (c, d, j, g), (d, a, e, j), (e, f, g, j)):
            self.face(pts, color, material)

    def weld(self):
        """Split at material, UV seams and creases. Smooth adjacent panel normals."""
        dst = Mesh()
        groups = {}
        lookup = []
        normals = []
        for i in range(0, len(self.vertices), 12):
            v = self.vertices[i : i + 12]
            normal = pygame.Vector3(v[3:6])
            key = (*v[:3], *v[6:])
            options = groups.setdefault(key, [])
            for index, ref in options:
                if ref.dot(normal) > 0.65:
                    normals[index] += normal
                    break
            else:
                index = len(normals)
                dst.vertices.extend(v)
                normals.append(normal.copy())
                options.append((index, normal))
            lookup.append(index)
        for i, n in enumerate(normals):
            dst.vertices[i * 12 + 3 : i * 12 + 6] = array("f", n.normalize())
        dst.indices.extend(lookup[i] for i in self.indices)
        return dst

    def upload(self, ctx, program):
        return Uploaded(ctx, program, self)


class Uploaded:
    def __init__(self, ctx, program, mesh):
        self.vbo = ctx.buffer(mesh.vertices.tobytes())
        self.ibo = ctx.buffer(mesh.indices.tobytes())
        self.vao = ctx.vertex_array(
            program,
            [(self.vbo, "3f 3f 3f 2f 1f", "p", "n", "color", "uv", "kind")],
            self.ibo,
            index_element_size=4,
        )

    def release(self):
        self.vao.release()
        self.ibo.release()
        self.vbo.release()

    def draw(self):
        self.vao.render()


class Dynamic:
    """Fixed-size streaming buffers, reused for skid and spray geometry."""

    def __init__(self, ctx, program):
        self.vbo = ctx.buffer(reserve=12 * 4 * 8192, dynamic=True)
        self.ibo = ctx.buffer(reserve=4 * 12288, dynamic=True)
        self.vao = ctx.vertex_array(
            program,
            [(self.vbo, "3f 3f 3f 2f 1f", "p", "n", "color", "uv", "kind")],
            self.ibo,
            index_element_size=4,
        )

    def draw(self, mesh):
        if len(mesh.vertices) > 12 * 8192 or len(mesh.indices) > 12288:
            raise ValueError("Dynamic mesh capacity exceeded")
        self.vbo.orphan()
        self.ibo.orphan()
        self.vbo.write(mesh.vertices)
        self.ibo.write(mesh.indices)
        self.length = len(mesh.indices)
        self.vao.render(vertices=self.length)

    def release(self):
        self.vao.release()
        self.ibo.release()
        self.vbo.release()


class WorldMesh:
    """Batch indexed geometry into conservative world-space visibility cells."""

    def __init__(self):
        self.cells = {}

    def face(self, points, color, material=0, uv=None):
        points = tuple(points)
        xs = [p[0] for p in points]
        ys = [p[1] for p in points]
        x, y = sum(xs) / len(xs), sum(ys) / len(ys)
        large = max(xs) - min(xs) > 300 or max(ys) - min(ys) > 300
        # Faces entirely below the mirror's fragment clip plane cannot contribute.
        # Store them together so the reflected draw skips their vertices too.
        key = None if large else (math.floor(x / 320), math.floor(y / 320))
        if max(p[2] for p in points) < 0.56:
            key = ("ground", key)
        if key not in self.cells:
            self.cells[key] = Mesh()
        self.cells[key].face(points, color, material, uv)

    plane = Mesh.plane
    box = Mesh.box

    def upload(self, ctx, program):
        batch = WorldBatch({key: mesh.upload(ctx, program) for key, mesh in self.cells.items()})
        batch.lamps = Planting(ctx, program, *self.lamps) if getattr(self, "lamps", None) else None
        batch.plants = Planting(ctx, program, *self.plants) if hasattr(self, "plants") else None
        return batch


class WorldBatch:
    def __init__(self, cells):
        self.cells = cells
        if None in cells:
            cells[None] = cells.pop(None)

    def release(self):
        if self.lamps:
            self.lamps.release()
        if self.plants:
            self.plants.release()
        for mesh in self.cells.values():
            mesh.release()

    def draw(self, eye, forward, quality, shadow=False, mirrored=False):
        eye = Vector2(eye)
        forward = Vector2(forward)
        # The large ground cell is completely occluded under the street.
        # Submit it last to preserve early depth rejection on opaque fragments.
        for key, mesh in self.cells.items():
            if key and key[0] == "ground":
                if mirrored or shadow:
                    continue
                key = key[1]
            if key is not None:
                rel = Vector2((key[0] + 0.5) * 320, (key[1] + 0.5) * 320) - eye
                # Conservative expanded sphere accounts for any geometry crossing cells.
                depth = rel.dot(forward)
                lateral = abs(rel.cross(forward))
                radius = 385
                if shadow and rel.length_squared() > (590 + radius) ** 2:
                    continue
                if not shadow and (depth < -radius or depth > 1810 + radius):
                    continue
                if not shadow and lateral > max(0, depth) * 1.65 + radius:
                    continue
            mesh.draw()
        if self.plants:
            self.plants.draw(eye, forward, quality, shadow)
        if self.lamps:
            self.lamps.draw(eye, forward, quality, shadow)


def wheel_mesh(style, wheels):
    """Tyre tread, sidewalls, hub and radial spokes; local Y is the axle."""
    mesh = Mesh()
    radius = style.radius
    width = style.tyre
    rings = [
        (-width / 2, radius * 0.83),
        (-width * 0.41, radius * 0.98),
        (-width * 0.32, radius),
        (width * 0.32, radius),
        (width * 0.41, radius * 0.98),
        (width / 2, radius * 0.83),
    ]
    count = 32

    def point(y, r, i):
        a = i * math.tau / count
        return r * math.cos(a), y, r * math.sin(a)

    for (y, r), (v, s) in zip(rings, rings[1:], strict=False):
        for i in range(count):
            mesh.face(
                [point(y, r, i), point(y, r, i + 1), point(v, s, i + 1), point(v, s, i)],
                (30, 32, 34) if i % 2 else (35, 36, 37),
            )
    for sign in (-1, 1):
        y = sign * (width / 2 + 0.04)
        mesh.face([point(y, radius * 0.82, i) for i in range(count)], (21, 23, 24))
        mesh.face(
            [point(y + sign * 0.08, radius * 0.59, i) for i in range(count)], (95, 101, 104), 2
        )
        mesh.face([point(y + sign * 0.12, radius * 0.48, i) for i in range(count)], (28, 31, 33))
        # Bead, machined rim lip and inset brake rotor behind the spokes.
        for inner, outer, depth, c in (
            (0.65, 0.83, 0.01, (37, 38, 40)),
            (0.54, 0.62, 0.146, (182, 184, 184)),
            (0.23, 0.446, 0.14, (89, 84, 80)),
        ):
            for i in range(count):
                mesh.face(
                    [
                        point(y + sign * depth, radius * r, j)
                        for j, r in ((i, inner), (i, outer), (i + 1, outer), (i + 1, inner))
                    ],
                    c,
                    8 if inner == 0.54 else 0,
                )
        spokes = (5, 8, 10)[wheels]
        for i in range(spokes):
            a = i * math.tau / spokes

            def spoke(r, o, a=a, y=y, sign=sign):
                return r * math.cos(a + o), y + sign * 0.19, r * math.sin(a + o)

            mesh.face(
                [
                    spoke(radius * 0.14, -0.19),
                    spoke(radius * 0.58, -0.10),
                    spoke(radius * 0.58, 0.10),
                    spoke(radius * 0.14, 0.19),
                ],
                (181, 186, 187),
                2,
            )
        mesh.face(
            [point(y + sign * 0.25, radius * 0.15, i) for i in range(count)], (144, 147, 149), 2
        )
    return mesh


def vehicle_body(appearance):
    return meshpack.load(Mesh(), appearance)


def crown(mesh, center, z, radius, height, color):
    rings = []
    for j in range(1, 6):
        a = math.pi * j / 6
        rings.append(
            [
                (
                    center.x + radius * math.sin(a) * math.cos(i * math.tau / 10),
                    center.y + radius * math.sin(a) * math.sin(i * math.tau / 10),
                    z + height * math.cos(a),
                )
                for i in range(10)
            ]
        )
    for j, row in enumerate(rings):
        for i, p in enumerate(row):
            q = row[(i + 1) % 10]
            c = tuple(min(255, round(v * (0.92 + 0.06 * ((j + i) % 3)))) for v in color)
            if j == 0:
                mesh.face((p, q, (*center, z + height)), c)
            if j == len(rings) - 1:
                mesh.face((q, p, (*center, z - height)), c)
            else:
                mesh.face((p, q, rings[j + 1][(i + 1) % 10], rings[j + 1][i]), c)


def world_mesh(street, atlas):
    track = street.track
    rng = random.Random(track.seed + 361)
    theme = THEMES.get(track.theme or track.id)
    scene_track = replace(track, id=track.theme, scenery=None) if track.theme else track
    themed_custom = bool(track.theme and track.scenery is not None)
    props = make_scene(scene_track) if themed_custom else street.city_props
    mesh = WorldMesh()
    mesh.plane(
        [Vector2(x, y) for x, y in [(-3000, -3000), (4500, -3000), (4500, 4500), (-3000, 4500)]],
        theme.ground if theme else (87, 90, 76),
        -1.2,
    )
    for color, coords in waterside_strips(scene_track) if themed_custom else street.water_strips:
        mesh.plane(coords, color, -0.5, 9)
    path = visual_path(track.path)
    sides = []
    for i, _p in enumerate(path):
        t = (path[(i + 1) % len(path)] - path[i - 1]).normalize()
        sides.append(Vector2(-t.y, t.x))
    half = track.width / 2

    def strip(a, b, s, t, lo, hi, z, color, mat=0):
        mesh.plane((a + s * lo, b + t * lo, b + t * hi, a + s * hi), color, z, mat)

    distance = 0
    for i, a in enumerate(path):
        j = (i + 1) % len(path)
        b = path[j]
        s = sides[i]
        t = sides[j]
        strip(a, b, s, t, -half - 19, half + 19, 0, (141, 134, 113))
        end = distance + a.distance_to(b)
        mesh.face(
            [
                (*(a - s * half), 0.32),
                (*(b - t * half), 0.32),
                (*(b + t * half), 0.32),
                (*(a + s * half), 0.32),
            ],
            (92, 95, 97),
            1,
            [
                (distance / 44, -half / 44),
                (end / 44, -half / 44),
                (end / 44, half / 44),
                (distance / 44, half / 44),
            ],
        )
        distance = end
        for side in (-1, 1):
            lo, hi = sorted((side * (half + 1), side * (half + 5)))
            strip(a, b, s, t, lo, hi, 0.8, (154, 150, 132))
            lo, hi = sorted((side * (half - 2), side * (half - 3.6)))
            strip(a, b, s, t, lo, hi, 0.41, (207, 201, 176))
            lo, hi = sorted((side * (half + 5), side * (half + 13)))
            strip(a, b, s, t, lo, hi, 0.6, (107, 113, 108))
    for dist in range(0, int(track.length), 42):
        p, f = track.sample(dist)
        s = Vector2(-f.y, f.x)
        q = p + f * 22
        strip(p, q, s, s, -1, 1, 0.46, (214, 185, 92))
        for sign in (-1, 1):
            if half > 54:
                line = half * 0.49 * sign
                end, t = track.sample(dist + 18)
                strip(
                    p, end, s, Vector2(-t.y, t.x), line - 0.75, line + 0.75, 0.49, (208, 204, 184)
                )
            lo, hi = sorted((sign * (half + 1), sign * (half + 5)))
            strip(p, q, s, s, lo, hi, 1.0, (205, 200, 182) if dist % 84 else (61, 65, 64))
    for dist in range(10, int(track.length), 17):
        p, f = track.sample(dist)
        s = Vector2(-f.y, f.x)
        p += s * rng.uniform(-half * 0.87, half * 0.87)
        q = p + f * rng.uniform(2, 13) + s * rng.uniform(-4, 4)
        mesh.plane([p - s * 0.22, q - s * 0.23, q + s * 0.22, p + s * 0.25], (40, 43, 45), 0.48)
    for prop in (*props, *street.furniture, *street.terrain):
        if prop.kind not in ("broadleaf", "pine", "palm"):
            for color, pts in prop.faces:
                mesh.face([(*p, z) for p, z in pts], color)
    if theme:
        streetscape(mesh, atlas, track, theme, Mesh)
    for x, y, w, h, height, style in street.buildings:
        color = ((147, 125, 98), (125, 140, 132), (154, 119, 91))[style]
        mesh.box(x, y, 0, w, h, height, color)
        for z in range(12, int(height) - 7, 13):
            for a in range(7, int(w) - 5, 12):
                mesh.box(x + a, y - 0.5, z, 6, 0.5, 8, (52, 67, 71), 3)
                mesh.box(x + a, y + h, z, 6, 0.5, 8, (52, 67, 71), 3)
            for a in range(7, int(h) - 5, 12):
                mesh.box(x - 0.5, y + a, z, 0.5, 6, 8, (52, 67, 71), 3)
                mesh.box(x + w, y + a, z, 0.5, 6, 8, (52, 67, 71), 3)
    # More distant building mass and trees for visual layering without copying road layouts.
    if theme:
        for i in range(36):
            p, f = track.sample(track.length * (i + 0.5) / 36)
            side = Vector2(-f.y, f.x)
            sign = -1 if theme.water else (-1 if i % 2 else 1)
            q = p + side * sign * (half + rng.uniform(135, 245))
            if track.nearest(q)[2] < half + 90:
                continue
            kind = theme.buildings[i % len(theme.buildings)]
            for color, pts in place(kind, q, f, rng.uniform(1.0, 1.5)).faces:
                mesh.face([(*p, z) for p, z in pts], color)
    if theme and (track.theme or track.id) in ("islamabad_margalla", "murree_hill"):
        for i in range(18):
            a = i * math.tau / 18
            p = Vector2(880 + math.cos(a) * 1150, 760 + math.sin(a) * 1150)
            if track.nearest(p)[2] > half + 150:
                crown(mesh, p, 0, rng.uniform(180, 330), rng.uniform(130, 250), theme.ridge)
    # Garden and seaside horizon depth: older courtyards and thin skyline profiles.
    if theme and (track.theme or track.id) in ("canal_ring", "karachi_seafront"):
        for i in range(30):
            p, f = track.sample(track.length * (i + 0.2) / 30)
            s = Vector2(-f.y, f.x)
            p -= s * (half + rng.uniform(280, 410))
            if track.nearest(p)[2] < half + 140:
                continue
            w, d, h = rng.uniform(28, 56), rng.uniform(27, 50), rng.uniform(48, 122)
            mesh.box(p.x, p.y, 0, w, d, h, (135, 139, 128) if theme.water else (139, 127, 109))
            for z in range(10, int(h) - 6, 12):
                mesh.box(p.x + 2, p.y - 0.2, z, w - 4, 0.4, 4, (73, 92, 94), 3)
                mesh.box(p.x + 2, p.y + d, z, w - 4, 0.4, 4, (73, 92, 94), 3)
    labels = [label for group in SIGN_LABELS.values() for label in group]
    signs = road_signs(scene_track) if themed_custom else street.signs
    board = pygame.image.load(str(resource_root() / "assets/directions.png")) if signs else None
    for sign in signs:
        p = sign.center.copy()
        tangent = sign.direction
        side = Vector2(-tangent.y, tangent.x)
        p += side * 16
        mesh.box(p.x - 1, p.y - 1, 0, 2, 2, 59, (84, 89, 87))
        mount = p + side * 27
        mesh.face([(*p, 57), (*mount, 57), (*mount, 59), (*p, 59)], (85, 94, 92))
        p = mount - tangent
        a, b = p - side * 24, p + side * 24
        uv = atlas.add(board.subsurface((0, labels.index(sign.label) * 128, 256, 128)))
        mesh.face([(*a, 45), (*b, 45), (*b, 69), (*a, 69)], (255, 255, 255), 6, uv)
    for item in track.scenery or ():
        if item["kind"] == "image":
            p = Vector2(item["x"], item["y"])
            s = Vector2(1, 0).rotate(item["rotation"] * 90) * 23
            uv = atlas.add(image_sprite(item))
            mesh.face(
                [(*(p - s), 0), (*(p + s), 0), (*(p + s), 46), (*(p - s), 46)],
                (255, 255, 255),
                6,
                uv,
            )
        else:
            for color, pts in scenery_faces(item):
                mesh.face([(*p, z) for p, z in pts], color)
    # Start line, physical road edge markings and streetlights.
    pos, f = track.sample(0)
    s = Vector2(-f.y, f.x)
    for i in range(12):
        for row in range(2):
            if (i + row) % 2:
                continue
            p = pos + f * (row * 5) + s * (-half + i * track.width / 12)
            strip(p, p + f * 5, s, s, 0, track.width / 12, 0.55, (221, 218, 198))
    poles = []
    for dist in range(45, int(track.length), 155):
        p, f = track.sample(dist)
        s = Vector2(-f.y, f.x)
        p -= s * (half + 12)
        if track.nearest(p)[2] < half + 6:
            continue
        poles.append((p.x, p.y, 1.0, math.atan2(s.y, s.x)))
    if poles:
        lamp = Mesh()
        # Local +X faces the carriageway. Fluted base, tapered post and cantilever.
        for z, top, r, tip in ((0, 6, 1.65, 1.28), (6, 51, 0.86, 0.44)):
            for i in range(8):
                lamp.face(
                    [
                        (
                            radius * math.cos(j * math.pi / 4),
                            radius * math.sin(j * math.pi / 4),
                            level,
                        )
                        for j, radius, level in (
                            (i, r, z),
                            (i + 1, r, z),
                            (i + 1, tip, top),
                            (i, tip, top),
                        )
                    ],
                    (83, 91, 90),
                    14,
                )
        lamp.box(-0.5, -0.48, 50, 10, 0.96, 1, (118, 122, 119), 14)
        lamp.box(7, -1.5, 49, 6, 3, 1.5, (60, 69, 68), 14)
        lamp.box(7.3, -1.3, 48.7, 5.4, 2.6, 0.38, (255, 225, 173), 15)
        mesh.lamps = lamp, poles
    return mesh


class Atlas:
    """Bounded 16x8 texture grid for validated custom images and signage."""

    def __init__(self):
        self.surface = pygame.Surface((2048, 1024), pygame.SRCALPHA, 32)
        self.count = 0

    def add(self, image):
        if self.count >= 128:
            raise ValueError("Scene texture limit exceeded")
        x = (self.count % 16) * 128
        y = (self.count // 16) * 128
        self.count += 1
        self.surface.blit(pygame.transform.smoothscale(image, (126, 126)), (x + 1, y + 1))
        u0, u1 = (x + 1.5) / 2048, (x + 126.5) / 2048
        v0, v1 = 1 - (y + 126.5) / 1024, 1 - (y + 1.5) / 1024
        return ((u0, v0), (u1, v0), (u1, v1), (u0, v1))


class GraphicsContextError(RuntimeError):
    """OpenGL reported a context/draw error."""


class Renderer:
    def __init__(self):
        self.ctx = moderngl.create_context(require=330)
        adapter = " / ".join(
            str(self.ctx.info.get(k, "unavailable"))
            for k in ("GL_VENDOR", "GL_RENDERER", "GL_VERSION")
        )
        logger().info("OpenGL adapter %s", adapter)
        require_hardware(self.ctx)
        try:
            self.initialize()
        except Exception as exc:
            raise GraphicsContextError(
                f"{adapter}\nHigh graphics initialization failed: {exc}"
            ) from exc

    def initialize(self):
        self.program = self.ctx.program(vertex_shader=VERTEX, fragment_shader=FRAGMENT)
        self.overlay_program = self.ctx.program(
            vertex_shader=OVERLAY_VERTEX, fragment_shader=OVERLAY_FRAGMENT
        )
        self.quad = self.ctx.buffer(array("f", (-1, -1, 1, -1, -1, 1, 1, 1)).tobytes())
        self.post = self.ctx.program(vertex_shader=OVERLAY_VERTEX, fragment_shader=RESOLVE)
        self.post_quad = self.ctx.simple_vertex_array(self.post, self.quad, "p")
        self.target = None
        self.targets = OrderedDict()
        self.last_passes = {}
        self.overlay = self.ctx.simple_vertex_array(self.overlay_program, self.quad, "p")
        self.sky_program = self.ctx.program(
            vertex_shader=OVERLAY_VERTEX, fragment_shader=SKY_FRAGMENT
        )
        self.sky_quad = self.ctx.simple_vertex_array(self.sky_program, self.quad, "p")
        self.ui = self.ctx.texture((1280, 720), 4)
        self.ui.swizzle = (
            "BGRA" if pygame.Surface((1, 1), pygame.SRCALPHA, 32).get_shifts()[0] == 16 else "RGBA"
        )
        self.ui.filter = (moderngl.LINEAR, moderngl.LINEAR)
        self.grain = self.ctx.texture(
            (256, 256), 4, (resource_root() / "assets/aggregate.rgba").read_bytes()
        )
        self.grain.build_mipmaps()
        self.grain.anisotropy = min(4.0, self.ctx.max_anisotropy)
        self.program["grain"] = 0
        self.program["atlas"] = 1
        self.program["depths"] = 2
        self.program["reflection"] = 3
        self.blank_depth = self.ctx.depth_texture((1, 1))
        self.depth = self.ctx.depth_texture((1024, 1024))
        self.depth.repeat_x = self.depth.repeat_y = False
        self.depth.filter = (moderngl.LINEAR, moderngl.LINEAR)
        self.light = self.ctx.framebuffer(depth_attachment=self.depth)
        self.reflected = self.ctx.texture((640, 360), 4)
        self.reflection_fb = self.ctx.framebuffer(
            [self.reflected], self.ctx.depth_renderbuffer((640, 360))
        )
        self.reflected.repeat_x = self.reflected.repeat_y = False
        self.reflected.filter = (moderngl.LINEAR, moderngl.LINEAR)
        self.program["damage"] = (0, 0, 0, 0)
        self.program["brake"] = 0.0
        self.program["paintColor"] = (241 / 255, 105 / 255, 40 / 255)
        self.program["decal"] = 0
        self.program["bodySize"] = (1, 1, 1)

        self.scene = None
        self.street = None
        self.atlas = None
        self.cars = {}
        self.scenes = OrderedDict()
        self.wheels = {}
        stage = Mesh()
        stage.plane(
            [Vector2(-105, -80), Vector2(105, -80), Vector2(105, 80), Vector2(-105, 80)],
            (55, 61, 63),
            -0.05,
        )
        for i in range(-96, 97, 16):
            stage.plane(
                [Vector2(i, -80), Vector2(i + 0.09, -80), Vector2(i + 0.09, 80), Vector2(i, 80)],
                (74, 78, 79),
                0.01,
            )
        for sign in (-1, 1):
            for i in range(-100, 101, 20):
                stage.box(i, sign * 74, 0, 19, 1, 45, (38, 46, 52))
                stage.box(i, sign * 73, 29, 17, 0.4, 0.75, (203, 216, 226), 4)
                stage.box(sign * 95, i, 0, 1, 19, 45, (36, 41, 44))
                stage.box(sign * 94, i, 29, 0.42, 18, 0.75, (203, 216, 226), 4)
                stage.box(i, sign * 73, 0, 18, 0.5, 1, (215, 76, 36), 4)
        self.stage = stage.upload(self.ctx, self.program)
        self.viewport = (0, 0, 1280, 720)
        self.dynamic = Dynamic(self.ctx, self.program)
        self.mark_cache = OrderedDict()
        spray = Mesh()
        for i in range(84):
            spray.face(
                [(i, 0.0, 0.0), (i, 1.0, 0.0), (i, 1.0, 1.0), (i, 0.0, 1.0)],
                (176, 189, 195),
                17,
                ((-1, -1), (1, -1), (1, 1), (-1, 1)),
            )
        self.spray = spray.upload(self.ctx, self.program)
        self.profile_next = False
        self.queries = []
        self.timer_queries_available = True
        self.shadow_key = None
        if self.ctx.error != "GL_NO_ERROR":
            raise GraphicsContextError("OpenGL initialization reported an error")

    def release(self):
        for scene, atlas, _, _ in self.scenes.values():
            scene.release()
            atlas.release()
        for mesh in (*self.cars.values(), *self.wheels.values()):
            mesh.release()
        self.stage.release()
        self.dynamic.release()
        for _, stream in self.mark_cache.values():
            stream.release()
        self.spray.release()
        for resource in (
            self.post_quad,
            self.post,
            self.blank_depth,
            self.light,
            self.depth,
            self.reflection_fb.depth_attachment,
            self.reflection_fb,
            self.reflected,
            self.grain,
            self.ui,
            self.overlay,
            self.overlay_program,
            self.sky_quad,
            self.sky_program,
            self.quad,
            self.program,
        ):
            resource.release()
        self.free_target()
        self.ctx.release()

    @staticmethod
    def release_target(target):
        target.depth_attachment.release()
        target.color_attachments[0].release()
        target.release()

    def free_target(self):
        for target in self.targets.values():
            self.release_target(target)
        self.targets.clear()
        self.target = None

    def select_target(self, size):
        if size not in self.targets:
            if len(self.targets) >= 4:
                self.release_target(self.targets.popitem(last=False)[1])
            image = self.ctx.texture(size, 4)
            image.repeat_x = image.repeat_y = False
            self.targets[size] = self.ctx.framebuffer([image], self.ctx.depth_renderbuffer(size))
        self.targets.move_to_end(size)
        self.target = self.targets[size]

    def begin(self, viewport, height):
        self.viewport = (viewport.x, height - viewport.bottom, viewport.width, viewport.height)
        self.screen_size = pygame.display.get_window_size()
        self.construction_ms = self.submission_ms = 0.0
        self.frame_views = []
        self.ctx.screen.use()
        self.ctx.scissor = None
        self.ctx.clear(0.07, 0.08, 0.08)

    def region(self, rect):
        x, y, w, h = self.viewport
        rx, ry, rw, rh = rect
        return (
            x + round(rx * w / 1280),
            y + h - round((ry + rh) * h / 720),
            max(1, round(rw * w / 1280)),
            max(1, round(rh * h / 720)),
        )

    def setup(self, rect, eye, heading, pitch, lens, night, wet, sky, player, beam, studio=False):
        viewport = self.region(rect)
        if not studio:
            viewport = (0, 0, *self.target.size)
            self.target.use()
        self.ctx.viewport = viewport
        self.ctx.scissor = viewport
        self.ctx.clear(*sky)
        self.ctx.disable(moderngl.DEPTH_TEST | moderngl.BLEND)
        self.sky_program["horizon"] = sky
        self.sky_program["night"] = float(night)
        self.sky_program["wet"] = float(wet)
        self.sky_program["angle"] = math.atan2(heading[1], heading[0])
        if not studio:
            self.sky_quad.render(moderngl.TRIANGLE_STRIP)
        self.ctx.enable(moderngl.DEPTH_TEST)
        p = self.program
        p["eye"] = eye
        p["heading"] = heading
        p["pitch"] = pitch
        p["lens"] = (lens, lens * viewport[2] / viewport[3])
        p["sun"] = (-0.44, -0.63, 0.72)
        p["night"] = float(night)
        p["wet"] = float(wet)
        p["sky"] = sky
        p["player"] = player
        p["beam"] = beam
        p["passID"] = 0
        p["quality"] = HIGH
        p["mirrors"] = 0
        p["shadows"] = 0
        p["indoors"] = int(studio)
        p["view"] = viewport
        self.grain.use(0)
        self.depth.use(2)
        self.reflected.use(3)

    def draw_mesh(self, mesh, origin=(0, 0, 0), yaw=0, roll=0, spin=0, dive=0):
        p = self.program
        p["origin"] = origin
        p["yaw"] = yaw
        p["roll"] = roll
        p["spin"] = spin
        p["dive"] = dive
        mesh.draw()

    def cache_scene(self, street):
        key = id(street.track)
        if key not in self.scenes:
            begin = time.perf_counter()
            if len(self.scenes) >= 3:
                _, (scene, atlas_texture, _, _) = self.scenes.popitem(last=False)
                scene.release()
                atlas_texture.release()
            atlas = Atlas()
            scene = world_mesh(street, atlas).upload(self.ctx, self.program)
            texture = self.ctx.texture(
                atlas.surface.get_size(), 4, pygame.image.tobytes(atlas.surface, "RGBA", True)
            )
            texture.build_mipmaps()
            texture.filter = (moderngl.LINEAR_MIPMAP_LINEAR, moderngl.LINEAR)
            texture.anisotropy = min(8.0, self.ctx.max_anisotropy)
            poles = (
                [
                    Vector2(x + 10 * math.cos(a), y + 10 * math.sin(a))
                    for x, y, _, a in scene.lamps.transforms
                ]
                if scene.lamps
                else []
            )
            self.construction_ms += (time.perf_counter() - begin) * 1000
            self.scenes[key] = (scene, texture, poles, street.track)
        self.scenes.move_to_end(key)
        self.scene, self.atlas, self.poles, _ = self.scenes[key]
        self.street = street

    def car(self, car):
        appearance = car.appearance
        if appearance.body not in self.cars:
            geom = vehicle_body(Appearance(body=appearance.body))
            self.cars[appearance.body] = geom.upload(self.ctx, self.program)
        style = DIMENSIONS[appearance.body]
        self.program["paintColor"] = tuple(c / 255 for c in appearance.color)
        self.program["decal"] = appearance.decal
        self.program["bodySize"] = (style.length, style.width, style.height)
        key = (appearance.body, appearance.wheels)
        if key not in self.wheels:
            self.wheels[key] = wheel_mesh(style, appearance.wheels).upload(self.ctx, self.program)
        x, y = car.position
        heading = car.heading
        roll, dive = car.body_roll, car.body_pitch
        self.program["damage"] = (
            car.damage.front / 100,
            car.damage.rear / 100,
            car.damage.left / 100,
            car.damage.right / 100,
        )
        self.program["brake"] = -1.0 if car.reverse_hold >= 0.3 else float(car.braking)
        self.ctx.enable(moderngl.BLEND)
        self.ctx.blend_func = moderngl.SRC_ALPHA, moderngl.ONE_MINUS_SRC_ALPHA
        self.draw_mesh(
            self.cars[appearance.body], (x, y, 0.32 + car.heave), heading, roll, dive=dive
        )
        self.ctx.disable(moderngl.BLEND)
        self.program["damage"] = (0, 0, 0, 0)
        self.program["brake"] = 0.0
        self.program["decal"] = 0
        self.program["paintColor"] = (241 / 255, 105 / 255, 40 / 255)

        f = Vector2(math.cos(heading), math.sin(heading))
        s = Vector2(-f.y, f.x)
        for axle in (-style.wheelbase / 2, style.wheelbase / 2):
            for sign in (-1, 1):
                pos = car.position + f * axle + s * (sign * (style.width / 2 - style.tyre * 0.53))
                steer = car.steer_angle if axle > 0 else 0
                self.draw_mesh(
                    self.wheels[key],
                    (*pos, style.radius + 0.32),
                    heading + steer,
                    0,
                    car.wheel_angles[2 * (axle > 0) + (sign > 0)],
                )
        # Persistent damage masks and brake lamps are actual car-space geometry.

    def measured_pass(self, name, draw):
        if not self.profile_next or not self.timer_queries_available:
            draw()
            return
        try:
            query = self.ctx.query(time=True)
        except moderngl.Error:
            self.timer_queries_available = False
            draw()
            return
        with query:
            draw()
        self.queries.append((name, query))

    def collect_timings(self):
        # Timer query collection can synchronize. Only explicit diagnostic samples use it.
        results = {}
        for name, query in self.queries:
            results[name] = results.get(name, 0.0) + query.elapsed / 1_000_000
        self.queries.clear()
        return results

    def drive(
        self, rect, camera, car, gate, vehicles, effects, settings, rear=False, showcase=None
    ):
        begin = time.perf_counter()
        self.cache_scene(camera.street)
        output = self.region(rect)
        settings.validate()
        size = output[2:]
        self.select_target(size)
        self.last_passes = {
            "high": False,
            "shadow": False,
            "reflection": False,
            "antialias": False,
            "effects": False,
        }
        f = Vector2(math.cos(camera.heading), math.sin(camera.heading))
        if rear:
            eye = car.position + f * 32
            f = -f
            height = 24
        else:
            distance, height = (60, 15.7) if camera.mode == 2 else (86, 27)
            height += 0.15 * camera.lag
            # Reduce chase reach when the proposed eye lies beyond a road edge.
            eye = car.position - f * (distance + camera.lag) + Vector2(-f.y, f.x) * camera.offset
            for _ in range(5):
                if camera.street.track.nearest(eye)[2] <= camera.street.track.width * 0.53:
                    break
                if eye.distance_to(car.position) < 49:
                    height += 4
                    break
                eye = eye.lerp(car.position, 0.16)
        if showcase is not None:
            f = f.rotate_rad(showcase)
            eye = car.position - f * 49
            height = 14.0
        elif effects and effects.shake:
            height += min(1.25, effects.shake * 5.0) * math.sin(143 * effects.shake)
        night = settings.lighting
        wet = settings.rain
        city = camera.street.track.theme or camera.street.track.id
        daylight = {
            "canal_ring": (0.68, 0.73, 0.67),
            "karachi_seafront": (0.59, 0.73, 0.78),
            "islamabad_margalla": (0.64, 0.73, 0.74),
            "murree_hill": (0.59, 0.66, 0.66),
        }.get(city, (0.67, 0.73, 0.70))
        sky = (0.095, 0.135, 0.19) if night else ((0.56, 0.63, 0.67) if wet else daylight)
        lens = (1.36 - camera.spread) * (1.15, 1.0, 0.85)[camera.fov]
        if rect[3] <= 360:
            lens *= 0.55
        self.setup(
            rect,
            (*eye, height),
            tuple(f),
            0.14
            if showcase is not None
            else (0.102 if camera.mode == 2 else 0.161) - 0.003 * camera.lag,
            lens,
            night,
            wet,
            sky,
            (*car.position, 0),
            (math.cos(car.heading), math.sin(car.heading)),
        )
        self.atlas.use(1)
        p = self.program
        p["quality"] = HIGH
        nearest = sorted(self.poles, key=car.position.distance_squared_to)[:6] if night else []
        p["poles"] = [tuple(v) for v in nearest] + [(1e4, 1e4)] * (6 - len(nearest))

        def draw_world(pass_id):
            p["passID"] = pass_id
            p["origin"] = (0, 0, 0)
            p["yaw"] = p["roll"] = p["spin"] = p["dive"] = 0.0
            self.scene.draw(
                car.position if pass_id == 1 else eye, f, HIGH, pass_id == 1, pass_id == 2
            )
            for other in vehicles:
                if other.position.distance_squared_to(car.position) < 850**2:
                    delta = other.position - eye
                    if pass_id == 1 and other.position.distance_squared_to(car.position) > 540**2:
                        continue
                    if pass_id != 1 and (
                        delta.dot(f) < -32
                        or abs(delta.cross(f)) > max(0.0, delta.dot(f)) * 1.7 + 30
                    ):
                        continue
                    self.car(other)
            if not rear:
                self.car(car)

        viewport = (0, 0, *size)
        self.ctx.scissor = None
        if not night:
            # Exact equality only: never use an out-of-date caster map.
            def pose(obj):
                return (
                    tuple(obj.position),
                    obj.heading,
                    obj.wheel_angles,
                    obj.body_roll,
                    obj.body_pitch,
                    obj.heave,
                    obj.steer_angle,
                    obj.appearance,
                    obj.damage.front,
                    obj.damage.rear,
                    obj.damage.left,
                    obj.damage.right,
                    obj.lateral_accel,
                    obj.longitudinal_accel,
                )

            shadow_key = (
                self.scene,
                tuple(car.position),
                rear,
                pose(car),
                tuple(pose(obj) for obj in vehicles),
            )
            if shadow_key != self.shadow_key:
                self.blank_depth.use(2)
                self.light.use()
                self.ctx.clear(depth=1)
                self.measured_pass("shadow", lambda: draw_world(1))
                self.shadow_key = shadow_key
            self.depth.use(2)
            p["shadows"] = 1
            self.last_passes["shadow"] = True
        if wet or city in ("karachi_seafront", "canal_ring"):
            self.grain.use(3)
            self.reflection_fb.use()
            factor = 1.0 if wet else 0.5
            p["mirrorScale"] = factor
            self.ctx.viewport = (0, 0, int(640 * factor), int(360 * factor))
            self.ctx.clear(*sky)
            self.measured_pass("reflection", lambda: draw_world(2))
            self.reflected.use(3)
            p["mirrors"] = 1
            self.last_passes["reflection"] = True
        self.target.use()
        self.ctx.viewport = viewport
        self.ctx.scissor = viewport
        self.measured_pass("scene", lambda: draw_world(0))
        self.last_passes["high"] = self.target.size == output[2:]
        self.measured_pass("effects", lambda: self.effects(effects, car, gate, wet))
        self.last_passes["effects"] = True
        self.ctx.screen.use()
        self.ctx.disable(moderngl.DEPTH_TEST)
        self.ctx.viewport = self.ctx.scissor = output
        self.target.color_attachments[0].use(0)
        self.post["image"] = 0
        self.post["quality"] = HIGH
        self.measured_pass("resolve", lambda: self.post_quad.render(moderngl.TRIANGLE_STRIP))

        self.last_passes["antialias"] = True
        self.frame_views.append((self.target.size, self.last_passes))
        self.submission_ms += (time.perf_counter() - begin) * 1000

    def effects(self, effects, car, gate, wet):
        mesh = Mesh()
        if gate is not None:
            s = Vector2(-gate.direction.y, gate.direction.x)
            for sign in (-1, 1):
                p = gate.center + s * gate.half_width * sign
                mesh.box(p.x - 1.5, p.y - 1.5, 0.5, 3, 3, 17, (219, 119, 44), 4)
            a, b = gate.center - s * gate.half_width, gate.center + s * gate.half_width
            f = gate.direction * 1.1
            mesh.plane([a - f, b - f, b + f, a + f], (197, 140, 69), 0.6, 4)
        if effects:
            if effects.marks:
                stream = self.mark_cache.pop(effects, None)
                if stream is None and len(self.mark_cache) >= 2:
                    self.mark_cache.popitem(last=False)[1][1].release()
                previous, buffer = stream or (None, Dynamic(self.ctx, self.program))
                self.program["origin"] = (0, 0, 0)
                self.program["yaw"] = self.program["roll"] = self.program["spin"] = self.program[
                    "dive"
                ] = 0.0
                # A new pair of skid marks is appended only on an emission tick.
                if previous is effects.marks[-1]:
                    buffer.vao.render(vertices=buffer.length)
                else:
                    skids = Mesh()
                    for p, h in list(effects.marks)[-180:]:
                        f = Vector2(math.cos(h), math.sin(h))
                        s = Vector2(-f.y, f.x)
                        skids.plane(
                            [p - s * 0.8, p + s * 0.8, p - f * 6 + s * 0.8, p - f * 6 - s * 0.8],
                            (34, 36, 36),
                            0.63,
                            5,
                        )
                    buffer.draw(skids)
                self.mark_cache[effects] = (effects.marks[-1], buffer)
            for piece in effects.debris:
                p = piece.position
                mesh.box(p.x, p.y, 2 + piece.age * 8, 1.3, 1.1, 1, (208, 148, 73), 4)
            for puff in effects.puffs:
                p = puff.position
                z = 2 + puff.age * 13
                r = 2 + puff.age * 7
                s = Vector2(-math.sin(car.heading), math.cos(car.heading)) * r
                mesh.face(
                    [(*(p - s), z - r), (*(p + s), z - r), (*(p + s), z + r), (*(p - s), z + r)],
                    (161, 167, 168),
                    13,
                    ((-1, -1), (1, -1), (1, 1), (-1, 1)),
                )
        if wet and car.speed_kmh > 15:
            self.ctx.enable(moderngl.BLEND)
            self.ctx.fbo.depth_mask = False
            self.program["sprayPhase"] = car.wheel_phase / math.tau
            self.draw_mesh(self.spray, (*car.position, 0.0), car.heading)
            self.ctx.fbo.depth_mask = True
            self.ctx.disable(moderngl.BLEND)
        if mesh.indices:
            p = self.program
            p["origin"] = (0, 0, 0)
            p["yaw"] = p["roll"] = p["spin"] = 0.0
            self.ctx.enable(moderngl.BLEND)
            self.ctx.fbo.depth_mask = False
            self.dynamic.draw(mesh)
            self.ctx.fbo.depth_mask = True
            self.ctx.disable(moderngl.BLEND)

    def garage(self, rect, car, angle):
        f = Vector2(math.cos(angle), math.sin(angle))
        eye = -f * 68
        self.setup(
            rect,
            (*eye, 20),
            tuple(f),
            0.19,
            1.54,
            0,
            0,
            (0.13, 0.16, 0.16),
            (0, 0, 0),
            tuple(f),
            studio=True,
        )
        self.program["beam"] = (1.0, 0.0)
        self.draw_mesh(self.stage)

        self.car(car)

    def present(self, canvas):
        self.ctx.viewport = self.viewport
        self.ctx.scissor = None
        self.ctx.disable(moderngl.DEPTH_TEST)
        self.ctx.enable(moderngl.BLEND)
        self.ctx.blend_func = moderngl.SRC_ALPHA, moderngl.ONE_MINUS_SRC_ALPHA
        # SDL's 32-bit canvas is contiguous. Flip in the overlay shader and
        # swizzle at sampling time instead of allocating and converting 3.5 MB.
        self.ui.write(canvas.get_view("1"))
        self.ui.use(0)
        self.overlay_program["image"] = 0
        self.measured_pass("overlay", lambda: self.overlay.render(moderngl.TRIANGLE_STRIP))
        self.ctx.disable(moderngl.BLEND)
        error = self.ctx.error
        if error != "GL_NO_ERROR":
            raise GraphicsContextError(f"OpenGL draw failed: {error}")

    def capture(self):
        # Explicit QA capture only. Blit the composed frame to an ordinary color
        # attachment before readback; default framebuffer read formats vary by driver.
        size = self.screen_size
        texture = self.ctx.texture(size, 4)
        framebuffer = self.ctx.framebuffer([texture])
        try:
            self.ctx.copy_framebuffer(framebuffer, self.ctx.screen)
            data = framebuffer.read(components=3, alignment=1)
            error = self.ctx.error
            if error != "GL_NO_ERROR":
                raise GraphicsContextError(f"OpenGL diagnostic capture failed: {error}")
            return pygame.image.frombytes(data, size, "RGB", True)
        finally:
            framebuffer.release()
            texture.release()
