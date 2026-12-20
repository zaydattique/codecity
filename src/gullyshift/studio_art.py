"""Shared world-space scenery for authored tracks."""

import io

import pygame
from pygame import Vector2

from gullyshift.studio_data import png_bytes


def scenery_faces(item):
    center = Vector2(item["x"], item["y"])
    axis = Vector2(1, 0).rotate(item["rotation"] * 90)
    side = Vector2(-axis.y, axis.x)
    kind = item["kind"]
    dimensions = {
        "barrier": (32, 5, 12),
        "market": (32, 25, 48),
        "wall": (38, 7, 36),
        "lamp": (3, 3, 56),
    }
    if kind not in dimensions:
        return []
    w, h, z = dimensions[kind]

    def point(x, y):
        return center + axis * x + side * y

    corners = [point(-w, -h), point(w, -h), point(w, h), point(-w, h)]
    colors = {
        "barrier": ((185, 77, 35), (117, 55, 34), (235, 151, 70)),
        "market": ((143, 91, 61), (101, 65, 46), (175, 124, 79)),
        "wall": ((136, 88, 62), (94, 65, 49), (166, 114, 77)),
        "lamp": ((65, 70, 64), (46, 52, 49), (220, 179, 112)),
    }
    front, side_color, roof = colors[kind]
    faces = []
    for i in range(4):
        a, b = corners[i], corners[(i + 1) % 4]
        faces.append((front if i % 2 else side_color, [(a, 0), (b, 0), (b, z), (a, z)]))
    faces.append((roof, [(p, z) for p in corners]))
    if kind in ("market", "barrier"):
        for i in range(6):
            a = -w + 2 * w * i / 6
            b = -w + 2 * w * (i + 1) / 6
            if kind == "market":
                faces.append(
                    (
                        (207, 155, 88) if i % 2 else (102, 128, 103),
                        [
                            (point(a, -h), z * 0.78),
                            (point(b, -h), z * 0.78),
                            (point(b, -h - 7), z * 0.66),
                            (point(a, -h - 7), z * 0.66),
                        ],
                    )
                )
            elif i % 2:
                faces.append(
                    (
                        (237, 212, 166),
                        [
                            (point(a, -h - 0.1), 2),
                            (point(b, -h - 0.1), 2),
                            (point(b, -h - 0.1), z),
                            (point(a, -h - 0.1), z),
                        ],
                    )
                )
    return faces


def image_sprite(item):
    image = pygame.image.load(io.BytesIO(png_bytes(item["image"])), "sprite.png")
    image = image.convert_alpha()
    scale = min(64 / image.get_width(), 64 / image.get_height(), 1)
    size = (max(1, round(image.get_width() * scale)), max(1, round(image.get_height() * scale)))
    image = pygame.transform.smoothscale(image, size)
    return pygame.transform.rotate(image, -90 * item["rotation"])
