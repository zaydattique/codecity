"""Direct OpenGL world presentation. No game simulation or per-frame framebuffer reads."""

import math
import random
from array import array
from dataclasses import replace

import moderngl
import pygame
from pygame import Vector2

from gullyshift.city_scene import THEMES, make_scene, place, sign_sprite, waterside_strips
from gullyshift.studio_art import image_sprite, scenery_faces
from gullyshift.track import visual_path
from gullyshift.vehicle_geometry import DIMENSIONS, body

VERTEX = """
#version 330
in vec3 p;
in vec3 n;
in vec3 color;
in vec2 uv;
in float kind;
uniform vec3 eye, origin;
uniform vec2 heading, lens;
uniform float yaw, roll, pitch, spin, shadow_pass;
uniform vec4 damage;
out vec3 local;
out vec3 world, normal, tint;
out vec2 tex;
out float material;
vec3 rotate(vec3 v) {
    float c=cos(spin), s=sin(spin);
    v.xz=mat2(c,-s,s,c)*v.xz;
    c=cos(roll); s=sin(roll);
    v.yz=mat2(c,s,-s,c)*v.yz;
    c=cos(yaw); s=sin(yaw);
    v.xy=mat2(c,s,-s,c)*v.xy;
    return v;
}
void main() {
    local=p;
    vec3 damaged=p;
    damaged.x*=1.-max(damage.x*smoothstep(5.,25.,p.x),
                       damage.y*smoothstep(5.,25.,-p.x))*.16;
    damaged.y*=1.-max(damage.z*smoothstep(4.,10.,-p.y),
                       damage.w*smoothstep(4.,10.,p.y))*.16;
    world=origin+rotate(damaged);
    if(shadow_pass>.5) world=vec3(world.xy+vec2(.52,.72)*world.z,.57);
    normal=normalize(rotate(n)); tint=color; tex=uv; material=kind;
    vec3 r=world-eye;
    float z=dot(r.xy,heading);
    float depth=z*cos(pitch)-r.z*sin(pitch);
    float up=z*sin(pitch)+r.z*cos(pitch);
    float x=dot(r.xy,vec2(-heading.y,heading.x));
    gl_Position=vec4(x*lens.x,up*lens.y,1.004*depth-4.008,depth);
}
"""

FRAGMENT = """
#version 330
uniform vec3 eye, sky, sun, player;
uniform vec2 beam;
uniform float night, wet, brake, shadow_pass;
uniform vec4 damage;
in vec3 local;
uniform sampler2D grain, atlas;
in vec3 world, normal, tint;
in vec2 tex;
in float material;
out vec4 frag;
void main() {
    vec3 N=normalize(normal);
    vec3 V=normalize(eye-world);
    if(dot(N,V)<0.) N=-N;
    vec3 L=normalize(sun);
    vec3 H=normalize(L+V);
    float diffuse=max(dot(N,L),0.);
    float dirt=texture(grain,world.xy/38.+world.z/55.).r;
    vec3 base=tint;
    if(material>5.5) {
        vec4 sample_color=texture(atlas,tex);
        if(sample_color.a<.46) discard;
        base=sample_color.rgb;
    }
    float ambient=mix(.56,.32,night);
    vec3 col=base*(ambient+diffuse*mix(.43,.16,night));
    if(material<.5) {
        col*=.90+.18*dirt;
        if(abs(N.z)<.3 && world.z>8.) {
            vec2 facade=vec2(abs(N.x)>.6?world.y:world.x,world.z);
            vec2 cell=fract(facade/vec2(9.,11.));
            float window=step(.19,cell.x)*step(cell.x,.73)*step(.22,cell.y)*step(cell.y,.76);
            if(base.r>.26 && base.g>.23 && abs(base.r-base.g)<.22)
                col=mix(col,mix(vec3(.11,.17,.19),vec3(.61,.49,.25),night*.48),window*.58);
        }
    }
    if(material>.5 && material<1.5) {
        col*=mix(.89+.23*dirt,.50+.22*dirt,wet);
        float gloss=pow(max(dot(N,H),0.),mix(18.,8.,wet));
        float reflection=pow(1.-abs(dot(N,V)),3.);
        col=mix(col,sky*.85,reflection*wet*.48);
        float streak=texture(grain,world.xy/vec2(22.,130.)).r;
        col+=vec3(1.,.82,.59)*gloss*(.08+.7*wet)*streak*(1.-night*.8);
        vec2 rel=world.xy-player.xy;
        float d=dot(rel,beam);
        float s=abs(dot(rel,vec2(-beam.y,beam.x)));
        float headlight=(1.-smoothstep(0.,30.+max(d,0.)*.27,s))*
                        smoothstep(0.,12.,d)*(1.-smoothstep(25.,205.,d));
        col+=headlight*night*vec3(.31,.27,.19);
        float rear=(1.-smoothstep(0.,16.,s))*
                   smoothstep(-80.,-4.,d)*(1.-smoothstep(-6.,0.,d));
        col+=wet*rear*vec3(.17,.015,.009);
    }
    if(material>1.5 && material<2.5) {
        float spec=pow(max(dot(N,H),0.),34.);
        float rim=pow(1.-abs(dot(N,V)),3.);
        vec3 reflected=reflect(-V,N);
        float sky_band=smoothstep(-.12,.40,reflected.z);
        col=mix(col,sky*(.52+sky_band*.48),.16+rim*.32);
        col+=vec3(.91,.86,.73)*spec*.50;
    }
    if(material>2.5 && material<3.5) {
        float rim=.25+pow(1.-abs(dot(N,V)),2.);
        col=mix(col,sky*.8,rim*.75)+pow(max(dot(N,H),0.),40.)*.29;
    }
    if(material>3.5 && material<4.5) {
        col=base*(.8+night*.8);
        if(brake>.5 && local.x< -8.) col+=vec3(.6,.04,.02);
    }
    float hit=max(max(damage.x*smoothstep(2.,20.,local.x),
                      damage.y*smoothstep(2.,20.,-local.x)),
                  max(damage.z*smoothstep(3.,9.,-local.y),
                      damage.w*smoothstep(3.,9.,local.y)));
    col=mix(col,vec3(.09,.10,.10),hit*smoothstep(.27,.65,dirt)*.9);
    if(material>4.5 && material<5.5) col=base;
    float fog=smoothstep(240.,mix(1800.,850.,wet),distance(eye,world))*.88;
    if(shadow_pass>.5) col=vec3(.095,.105,.105);
    frag=vec4(mix(clamp(col,0.,1.),sky,fog),1.);
}
"""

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
void main() { color=texture(image,uv); }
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
    vec2 p=vec2(uv.x*6.+angle*1.2,uv.y*6.);
    float cloud=noise(p)*.52+noise(p*2.2)*.30+noise(p*5.)*.18;
    sky=mix(sky,mix(vec3(.84,.83,.77),vec3(.12,.16,.23),night),
            smoothstep(.52,.82,cloud)*smoothstep(.3,.8,uv.y)*.66);
    float sun=length(vec2((uv.x-.78)*1.75,uv.y-.80));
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
        self.vbo.write(mesh.vertices.tobytes())
        self.ibo.write(mesh.indices.tobytes())
        self.vao.render(vertices=len(mesh.indices))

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
        key = None if large else (math.floor(x / 320), math.floor(y / 320))
        if key not in self.cells:
            self.cells[key] = Mesh()
        self.cells[key].face(points, color, material, uv)

    plane = Mesh.plane
    box = Mesh.box

    def upload(self, ctx, program):
        return WorldBatch({key: mesh.upload(ctx, program) for key, mesh in self.cells.items()})


class WorldBatch:
    def __init__(self, cells):
        self.cells = cells

    def release(self):
        for mesh in self.cells.values():
            mesh.release()

    def draw(self, eye, forward, quality):
        eye = Vector2(eye)
        forward = Vector2(forward)
        for key, mesh in self.cells.items():
            if key is not None:
                rel = Vector2((key[0] + 0.5) * 320, (key[1] + 0.5) * 320) - eye
                # Conservative expanded sphere accounts for any geometry crossing cells.
                depth = rel.dot(forward)
                lateral = abs(rel.cross(forward))
                radius = 385
                if depth < -radius or depth > (1350 if quality == 0 else 2100) + radius:
                    continue
                if lateral > max(0, depth) * 1.65 + radius:
                    continue
            mesh.draw()


def wheel_mesh(style, wheels):
    """Tyre tread, sidewalls, hub and radial spokes; local Y is the axle."""
    mesh = Mesh()
    radius = style.radius
    width = style.tyre
    rings = [
        (-width / 2, radius * 0.83),
        (-width * 0.4, radius * 0.96),
        (width * 0.4, radius * 0.96),
        (width / 2, radius * 0.83),
    ]
    count = 24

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
    return body(Mesh(), appearance)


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
        mesh.plane(coords, color, -0.5, 1)
    path = visual_path(track.path)
    sides = []
    for i, _p in enumerate(path):
        t = (path[(i + 1) % len(path)] - path[i - 1]).normalize()
        sides.append(Vector2(-t.y, t.x))
    half = track.width / 2

    def strip(a, b, s, t, lo, hi, z, color, mat=0):
        mesh.plane((a + s * lo, b + t * lo, b + t * hi, a + s * hi), color, z, mat)

    for i, a in enumerate(path):
        j = (i + 1) % len(path)
        b = path[j]
        s = sides[i]
        t = sides[j]
        strip(a, b, s, t, -half - 19, half + 19, 0, (141, 134, 113))
        strip(a, b, s, t, -half, half, 0.32, (76, 79, 80), 1)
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
            lo, hi = sorted((sign * (half + 1), sign * (half + 5)))
            strip(p, q, s, s, lo, hi, 1.0, (205, 200, 182) if dist % 84 else (61, 65, 64))
    for dist in range(10, int(track.length), 17):
        p, f = track.sample(dist)
        s = Vector2(-f.y, f.x)
        p += s * rng.uniform(-half * 0.87, half * 0.87)
        q = p + f * rng.uniform(2, 13) + s * rng.uniform(-4, 4)
        mesh.plane([p - s * 0.22, q - s * 0.23, q + s * 0.22, p + s * 0.25], (40, 43, 45), 0.48)
    for prop in (*props, *street.furniture, *street.terrain):
        if prop.kind == "broadleaf":
            c = prop.center
            h = prop.height
            mesh.box(c.x - 1.6, c.y - 1.6, 0, 3.2, 3.2, h * 0.62, (91, 72, 51))
            for dx, dy, dz, r in (
                (0, 0, 0.72, 0.31),
                (-0.2, 0.05, 0.60, 0.24),
                (0.17, -0.10, 0.66, 0.23),
                (0.02, 0.18, 0.77, 0.20),
            ):
                crown(
                    mesh,
                    c + Vector2(dx, dy) * h,
                    dz * h,
                    r * h,
                    r * h * 0.72,
                    (68 + rng.randrange(12), 95 + rng.randrange(17), 53 + rng.randrange(12)),
                )
        else:
            for color, pts in prop.faces:
                mesh.face([(*p, z) for p, z in pts], color)
        if prop.kind in ("broadleaf", "pine", "palm"):
            c = prop.center
            # Soft-edged ground contact approximated with layered projected shadows.
            mesh.plane(
                [
                    c
                    + Vector2(
                        math.cos(i * math.tau / 12) * 18 + 5, math.sin(i * math.tau / 12) * 12 + 8
                    )
                    for i in range(12)
                ],
                (54, 65, 50),
                0.04,
                5,
            )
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
    for sign in street.signs:
        p = sign.center
        tangent = sign.direction
        side = Vector2(-tangent.y, tangent.x)
        mesh.box(p.x - 1, p.y - 1, 0, 2, 2, 33, (71, 77, 77))
        a, b = p - side * 17, p + side * 17
        uv = atlas.add(sign_sprite(sign.label, 128, 48))
        mesh.face([(*a, 22), (*b, 22), (*b, 34), (*a, 34)], (255, 255, 255), 6, uv)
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
    for dist in range(45, int(track.length), 155):
        p, f = track.sample(dist)
        s = Vector2(-f.y, f.x)
        p -= s * (half + 12)
        if track.nearest(p)[2] < half + 6:
            continue
        mesh.box(p.x - 1, p.y - 1, 0, 2, 2, 51, (105, 109, 104))
        mesh.box(p.x - 4, p.y - 3, 50, 8, 6, 2, (232, 210, 159), 4)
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


class Renderer:
    def __init__(self):
        self.ctx = moderngl.create_context(require=330)
        self.program = self.ctx.program(vertex_shader=VERTEX, fragment_shader=FRAGMENT)
        self.overlay_program = self.ctx.program(
            vertex_shader=OVERLAY_VERTEX, fragment_shader=OVERLAY_FRAGMENT
        )
        self.quad = self.ctx.buffer(array("f", (-1, -1, 1, -1, -1, 1, 1, 1)).tobytes())
        self.overlay = self.ctx.simple_vertex_array(self.overlay_program, self.quad, "p")
        self.sky_program = self.ctx.program(
            vertex_shader=OVERLAY_VERTEX, fragment_shader=SKY_FRAGMENT
        )
        self.sky_quad = self.ctx.simple_vertex_array(self.sky_program, self.quad, "p")
        self.ui = self.ctx.texture((1280, 720), 4)
        self.ui.filter = (moderngl.LINEAR, moderngl.LINEAR)
        rng = random.Random(831)
        self.grain = self.ctx.texture(
            (128, 128), 1, bytes(rng.randrange(25, 230) for _ in range(16384))
        )
        self.grain.build_mipmaps()
        self.grain.use(0)
        self.program["grain"] = 0
        self.program["atlas"] = 1
        self.program["damage"] = (0, 0, 0, 0)
        self.program["brake"] = 0.0
        self.program["shadow_pass"] = 0.0
        self.scene = None
        self.street = None
        self.atlas = None
        self.cars = {}
        self.wheels = {}
        self.shadow = Mesh()
        self.shadow.plane(
            [
                Vector2(math.cos(i * math.tau / 28) * 25, math.sin(i * math.tau / 28) * 12)
                for i in range(28)
            ],
            (33, 36, 36),
            0.55,
            5,
        )
        self.shadow = self.shadow.upload(self.ctx, self.program)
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
        self.stage = stage.upload(self.ctx, self.program)
        self.viewport = (0, 0, 1280, 720)
        self.dynamic = Dynamic(self.ctx, self.program)
        self.last_frame = None

    def release(self):
        if self.scene:
            self.scene.release()
            self.atlas.release()
        for mesh in (*self.cars.values(), *self.wheels.values()):
            mesh.release()
        self.shadow.release()
        self.stage.release()
        self.dynamic.release()
        self.ctx.release()

    def begin(self, viewport, height):
        self.viewport = (viewport.x, height - viewport.bottom, viewport.width, viewport.height)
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
        self.grain.use(0)

    def draw_mesh(self, mesh, origin=(0, 0, 0), yaw=0, roll=0, spin=0):
        p = self.program
        p["origin"] = origin
        p["yaw"] = yaw
        p["roll"] = roll
        p["spin"] = spin
        mesh.draw()

    def cache_scene(self, street):
        if self.street is street:
            return
        if self.scene:
            self.scene.release()
            self.atlas.release()
        atlas = Atlas()
        self.scene = world_mesh(street, atlas).upload(self.ctx, self.program)
        self.atlas = self.ctx.texture(
            atlas.surface.get_size(), 4, pygame.image.tobytes(atlas.surface, "RGBA", True)
        )
        self.atlas.filter = (moderngl.LINEAR, moderngl.LINEAR)
        self.street = street

    def car(self, car):
        appearance = car.appearance
        if appearance not in self.cars:
            if len(self.cars) >= 48:
                self.cars.pop(next(iter(self.cars))).release()
            self.cars[appearance] = vehicle_body(appearance).upload(self.ctx, self.program)
        key = (appearance.body, appearance.wheels)
        style = DIMENSIONS[appearance.body]
        if key not in self.wheels:
            self.wheels[key] = wheel_mesh(style, appearance.wheels).upload(self.ctx, self.program)
        x, y = car.position
        heading = car.heading
        self.program["shadow_pass"] = 1.0
        self.draw_mesh(self.cars[appearance], (x, y, 0), heading)
        self.program["shadow_pass"] = 0.0
        roll = max(-0.13, min(0.13, car.yaw_rate * 0.10))
        squat = max(-0.8, min(0.8, -car.longitudinal_accel * 0.075))
        self.program["damage"] = (
            car.damage.front / 100,
            car.damage.rear / 100,
            car.damage.left / 100,
            car.damage.right / 100,
        )
        self.program["brake"] = float(car.braking)
        self.draw_mesh(self.cars[appearance], (x, y, squat), heading, roll)
        self.program["damage"] = (0, 0, 0, 0)
        self.program["brake"] = 0.0

        f = Vector2(math.cos(heading), math.sin(heading))
        s = Vector2(-f.y, f.x)
        for axle in (-style.wheelbase / 2, style.wheelbase / 2):
            for sign in (-1, 1):
                pos = car.position + f * axle + s * (sign * (style.width / 2 - style.tyre * 0.53))
                steer = car.steer_angle if axle > 0 else 0
                self.draw_mesh(
                    self.wheels[key], (*pos, style.radius), heading + steer, 0, car.wheel_phase
                )
        # Persistent damage masks and brake lamps are actual car-space geometry.

    def drive(self, rect, camera, car, gate, vehicles, effects, settings, rear=False):
        self.cache_scene(camera.street)
        f = Vector2(math.cos(camera.heading), math.sin(camera.heading))
        if rear:
            eye = car.position + f * 32
            f = -f
            height = 24
        else:
            distance, height = (56, 21) if camera.mode == 2 else (100, 38)
            # Reduce chase reach when the proposed eye lies beyond a road edge.
            eye = camera.position - f * distance + Vector2(-f.y, f.x) * 3.0
            if camera.street.track.nearest(eye)[2] > camera.street.track.width * 0.65:
                eye = car.position - f * min(distance, 45)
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
        lens = (1.26 - min(0.17, car.speed_kmh * 0.0008)) * (1.15, 1.0, 0.85)[camera.fov]
        if rect[3] <= 360:
            lens *= 0.55
        self.setup(
            rect,
            (*eye, height),
            tuple(f),
            0.10,
            lens,
            night,
            wet,
            sky,
            (*car.position, 0),
            (math.cos(car.heading), math.sin(car.heading)),
        )
        self.atlas.use(1)
        p = self.program
        p["origin"] = (0, 0, 0)
        p["yaw"] = p["roll"] = p["spin"] = 0.0
        self.scene.draw(eye, f, settings.quality)
        for other in vehicles:
            if other.position.distance_squared_to(car.position) < 850**2:
                self.car(other)
        if not rear:
            self.car(car)
        self.effects(effects, car, gate, wet, settings.quality)

    def effects(self, effects, car, gate, wet, quality):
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
            for p, h in list(effects.marks)[
                -(60 if quality == 0 else 120 if quality == 2 else 180) :
            ]:
                f = Vector2(math.cos(h), math.sin(h))
                s = Vector2(-f.y, f.x)
                mesh.plane(
                    [p - s * 0.8, p + s * 0.8, p - f * 6 + s * 0.8, p - f * 6 - s * 0.8],
                    (34, 36, 36),
                    0.63,
                    5,
                )
            for piece in effects.debris:
                p = piece.position
                mesh.box(p.x, p.y, 2 + piece.age * 8, 1.3, 1.1, 1, (208, 148, 73), 4)
            for puff in effects.puffs:
                p = puff.position
                z = 2 + puff.age * 13
                r = 2 + puff.age * 7
                mesh.face(
                    [
                        (p.x - r, p.y, z),
                        (p.x, p.y - r, z + r),
                        (p.x + r, p.y, z),
                        (p.x, p.y + r, z - r),
                    ],
                    (149, 151, 149),
                )
        if wet and car.speed_kmh > 15:
            f = Vector2(math.cos(car.heading), math.sin(car.heading))
            s = Vector2(-f.y, f.x)
            for i in range(10 if quality == 0 else 16 if quality == 2 else 22):
                age = (i / 22 + car.wheel_phase / math.tau) % 1
                p = car.position - f * (15 + age * 45) + s * ((-1 if i % 2 else 1) * (8 + age * 8))
                mesh.face(
                    [(*p, 1 + age * 3), (*(p + s * 1.6), 2 + age * 4), (*(p - f * 4), 1)],
                    (170, 188, 194),
                    4,
                )
        if mesh.indices:
            p = self.program
            p["origin"] = (0, 0, 0)
            p["yaw"] = p["roll"] = p["spin"] = 0.0
            self.dynamic.draw(mesh)

    def garage(self, rect, car, angle):
        f = Vector2(math.cos(angle), math.sin(angle))
        eye = -f * 68
        self.setup(
            rect,
            (*eye, 25),
            tuple(f),
            0.26,
            1.3,
            0,
            0,
            (0.13, 0.16, 0.16),
            (0, 0, 0),
            tuple(f),
            studio=True,
        )
        self.draw_mesh(self.stage)
        self.car(car)

    def present(self, canvas):
        self.ctx.viewport = self.viewport
        self.ctx.scissor = None
        self.ctx.disable(moderngl.DEPTH_TEST)
        self.ctx.enable(moderngl.BLEND)
        self.ctx.blend_func = moderngl.SRC_ALPHA, moderngl.ONE_MINUS_SRC_ALPHA
        self.ui.write(pygame.image.tobytes(canvas, "RGBA", True))
        self.ui.use(0)
        self.overlay_program["image"] = 0
        self.overlay.render(moderngl.TRIANGLE_STRIP)
        self.ctx.disable(moderngl.BLEND)

    def capture(self):
        # Explicit QA capture only. Read before the swap where possible.
        size = self.ctx.screen.size
        data = self.ctx.screen.read(components=3, alignment=1)
        return pygame.image.frombytes(data, size, "RGB", True)
