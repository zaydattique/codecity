"""Render the live preview at four angles and capture real driving across the roster."""

import argparse
import math
import tempfile
from pathlib import Path

import pygame
from verify_upgrade import Settings, capture, game_for, start, step

from gullyshift.garage import Build


def proof(g, out):
    capture(g, out / "menu.png")
    for spec in g.catalog:
        g.profile.builds[spec.id] = Build()
        g.profile.active = spec.id
        g.screen = "menu"
        g.selected = 1
        g.activate()
        sheet = pygame.Surface((1188, 402))
        for i, angle in enumerate((math.pi, 0, math.pi / 2, 0.69)):
            g.garage.angle = angle
            g.draw(capture=True)
            if not g.gpu:
                raise RuntimeError(g.renderer_warning)
            surface = g.capture_surface()
            sheet.blit(surface, (594 * (i % 2), 201 * (i // 2)), (327, 108, 594, 201))
        pygame.image.save(sheet, out / f"{spec.id}-angles.png")
        capture(g, out / f"{spec.id}-garage.png")
        d = start(g, "canal_ring")
        for _ in range(130):
            step(g, d)
        capture(g, out / f"{spec.id}-driving.png")
    for city in (
        "canal_ring",
        "karachi_seafront",
        "islamabad_margalla",
        "murree_hill",
        "ring_express",
        "walled_bazaar",
    ):
        for wet in (False, True):
            g.settings.lighting = int(wet)
            g.settings.rain = wet
            d = start(g, city)
            for _ in range(180):
                step(g, d)
            capture(g, out / f"{city}-{'wet' if wet else 'day'}.png")
    g.settings.quality = 0
    start(g, "karachi_seafront", 3)
    capture(g, out / "local.png")
    g.screen = "menu"
    g.selected = 4
    g.activate()
    g.studio.starter()
    capture(g, out / "studio.png")
    g.gpu.release()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        proof(game_for(Path(tmp) / "settings.json", "opengl", Settings(1, 1, 0)), args.out)
