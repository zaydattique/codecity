"""Capture actual garage previews and a driving frame for each roster car."""

import argparse
import math
import os
import tempfile
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame

from gullyshift.app import Game
from gullyshift.config import Settings
from gullyshift.garage import Build, load_catalog
from gullyshift.garage_ui import GarageScreen


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    args.directory.mkdir(parents=True, exist_ok=True)
    pygame.init()
    try:
        with tempfile.TemporaryDirectory() as temporary:
            game = Game(Settings(volume=0), Path(temporary) / "settings.json")
            catalog = load_catalog()
            for index, spec in enumerate(catalog):
                sheet = pygame.Surface((1280, 900))
                sheet.fill((19, 22, 24))
                font = game.fonts[32]
                sheet.blit(font.render(spec.name, True, (244, 237, 222)), (28, 12))
                garage = GarageScreen(catalog, game.profile, Path(temporary) / "garage.json")
                garage.index = index
                for view, angle in enumerate((0.6, 2.2, 3.7, 5.3)):
                    garage.angle = angle
                    image = garage.vehicle_image()
                    x, y = (view % 2) * 640, 55 + (view // 2) * 195
                    scale = min(600 / image.get_width(), 180 / image.get_height())
                    image = pygame.transform.smoothscale(
                        image, (round(image.get_width() * scale), round(image.get_height() * scale))
                    )
                    sheet.blit(image, image.get_rect(center=(x + 320, y + 95)))
                game.profile.builds[spec.id] = Build()
                game.profile.active = spec.id
                game.event_mode = 2
                game.start()
                pos, tangent = game.track.sample(240)
                game.car.position = pos
                game.car.heading = math.atan2(tangent.y, tangent.x)
                game.car.velocity = tangent * (60 / 0.36)
                game.camera.position = pos.copy()
                game.camera.heading = game.car.heading
                game.race.countdown = 0
                game.race.elapsed = 2
                game.draw()
                sheet.blit(pygame.transform.smoothscale(game.canvas, (640, 360)), (320, 450))
                pygame.image.save(sheet, args.directory / f"{spec.id}.png")
    finally:
        pygame.quit()


if __name__ == "__main__":
    main()
