"""Compare a textured ModernGL scene prototype with the playable software chase.

Install requirements-gl-probe.txt separately. EGL is useful on Linux without a display.
This prototype measures framebuffer readback and Pygame presentation, not just GPU submission.
"""

import argparse
import json
import math
import os
import platform
import random
import statistics
import time
from pathlib import Path

import pygame
from pygame import Vector2

from gullyshift.car_mesh import body_mesh
from gullyshift.physics import Car
from gullyshift.render import Camera, Street
from gullyshift.track import load_track

VERTEX = """
#version 330
in vec3 position;
in vec3 color;
in vec2 uv;
uniform vec2 origin;
uniform vec2 forward;
uniform vec2 right;
uniform float focal;
out vec3 tint;
out vec2 texcoord;
out float distance_to_camera;
void main() {
    vec2 rel = position.xy - origin;
    float depth = dot(rel, forward);
    float x = dot(rel, right);
    float near_plane = 12.0;
    float far_plane = 2500.0;
    float a = (far_plane + near_plane) / (far_plane - near_plane);
    float b = -2.0 * far_plane * near_plane / (far_plane - near_plane);
    gl_Position = vec4(x * focal / 640.0,
        depth / 3.0 - (95.0 - position.z) * focal / 360.0,
        a * depth + b, depth);
    tint = color;
    texcoord = uv;
    distance_to_camera = depth;
}
"""
FRAGMENT = """
#version 330
uniform sampler2D asphalt;
in vec3 tint;
in vec2 texcoord;
in float distance_to_camera;
out vec4 fragment;
void main() {
    float grain = texture(asphalt, texcoord).r;
    vec3 shaded = tint * (0.82 + grain * 0.30);
    float haze = smoothstep(700.0, 2400.0, distance_to_camera) * 0.65;
    fragment = vec4(mix(shaded, vec3(0.51, 0.59, 0.60), haze), 1.0);
}
"""


def scene_vertices(street, car):
    vertices = []

    def face(points, color):
        for i in range(1, len(points) - 1):
            for x, y, z in (points[0], points[i], points[i + 1]):
                vertices.extend((x, y, z, *(c / 255 for c in color), x / 32, y / 32))

    face([(-2500, -2500, -1), (4500, -2500, -1), (4500, 4500, -1), (-2500, 4500, -1)], (71, 72, 66))
    edges = street.track.path
    for i, p in enumerate(edges):
        q = edges[(i + 1) % len(edges)]
        tangent = (q - edges[i - 1]).normalize()
        next_tangent = (edges[(i + 2) % len(edges)] - p).normalize()
        side = Vector2(-tangent.y, tangent.x)
        next_side = Vector2(-next_tangent.y, next_tangent.x)
        for width, color, z in (
            (street.track.width / 2 + 8, (190, 159, 114), 0),
            (street.track.width / 2, (54, 59, 61), 0.5),
        ):
            face(
                [
                    (v.x, v.y, z)
                    for v in (
                        p - side * width,
                        q - next_side * width,
                        q + next_side * width,
                        p + side * width,
                    )
                ],
                color,
            )
    for p, tangent, side in street.camera_markings if hasattr(street, "camera_markings") else ():
        face(
            [
                (v.x, v.y, 0.8)
                for v in (p - side, p + tangent * 16 - side, p + tangent * 16 + side, p + side)
            ],
            (160, 155, 140),
        )
    for x, y, w, h, tall, style in street.buildings:
        base = [(x, y), (x + w, y), (x + w, y + h), (x, y + h)]
        for i, (a, b) in enumerate(base):
            c, d = base[(i + 1) % 4]
            face(
                [(a, b, 0), (c, d, 0), (c, d, tall), (a, b, tall)],
                ((105, 89, 70), (87, 106, 99), (122, 89, 70))[style],
            )
        face([(a, b, tall) for a, b in base], (130, 115, 90))
    f = Vector2(math.cos(car.heading), math.sin(car.heading))
    side = Vector2(-f.y, f.x)
    for color, coords in body_mesh(car.appearance):
        face([(*(car.position + f * x + side * y), z) for x, y, z in coords], color)
    from array import array

    return array("f", vertices).tobytes()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--frames", type=int, default=300)
    parser.add_argument("--backend", default=None, help="EGL on headless Linux: egl")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if args.frames < 30:
        parser.error("At least 30 frames required")
    os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
    os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
    import moderngl

    pygame.display.init()
    pygame.display.set_mode((1280, 720))
    try:
        ctx = moderngl.create_standalone_context(
            require=330, **({"backend": args.backend} if args.backend else {})
        )
    except Exception as exc:
        raise SystemExit(f"OpenGL 3.3 unavailable: {exc}") from exc
    street = Street(load_track(), 1)
    car = Car.at_start(street.track)
    camera = Camera(street, car)
    program = ctx.program(vertex_shader=VERTEX, fragment_shader=FRAGMENT)
    buffer = ctx.buffer(scene_vertices(street, car))
    vao = ctx.vertex_array(program, [(buffer, "3f 3f 2f", "position", "color", "uv")])
    rng = random.Random(214)
    texture = ctx.texture((128, 128), 1, bytes(rng.randrange(75, 180) for _ in range(128 * 128)))
    texture.build_mipmaps()
    texture.use()
    target = ctx.simple_framebuffer((1280, 720), components=4)
    ctx.enable(moderngl.DEPTH_TEST)
    surface = pygame.Surface((1280, 720)).convert()
    program["focal"] = 680
    program["asphalt"] = 0

    def gl_frame():
        f = Vector2(math.cos(camera.heading), math.sin(camera.heading))
        origin = camera.position - f * 190
        program["origin"] = tuple(origin)
        program["forward"] = tuple(f)
        program["right"] = (-f.y, f.x)
        target.use()
        target.clear(0.51, 0.59, 0.60)
        vao.render()
        data = target.read(components=4)
        image = pygame.image.frombuffer(data, (1280, 720), "RGBA")
        surface.blit(pygame.transform.flip(image, False, True), (0, 0))
        pygame.display.get_surface().blit(surface, (0, 0))
        pygame.display.flip()

    def software_frame():
        camera.render(surface, car)
        pygame.display.get_surface().blit(surface, (0, 0))
        pygame.display.flip()

    def measure(fn):
        for _ in range(30):
            fn()
        times = []
        for _ in range(args.frames):
            start = time.perf_counter()
            fn()
            times.append((time.perf_counter() - start) * 1000)
        return {
            "fps": round(1000 / statistics.mean(times), 2),
            "p95_ms": round(sorted(times)[round((len(times) - 1) * 0.95)], 3),
        }

    report = {
        "platform": platform.platform(),
        "renderer": ctx.info["GL_RENDERER"],
        "gl_version": ctx.version_code,
        "frames": args.frames,
        "resolution": [1280, 720],
        "backend": args.backend or "default",
        "conditions": "Static solo scene, 30 warmup frames, readback and SDL presentation. "
        "GL is a prototype, not feature-equivalent to gameplay.",
        "gl_prototype": measure(gl_frame),
        "software": measure(software_frame),
    }
    result = json.dumps(report, indent=2)
    print(result)
    if args.output:
        args.output.write_text(result + "\n", encoding="utf-8")
    ctx.release()
    pygame.quit()


if __name__ == "__main__":
    main()
