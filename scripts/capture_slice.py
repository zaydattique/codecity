"""Capture a deterministic in-game chase frame for visual comparison."""

import argparse
import os
import tempfile
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame
from pygame import Vector2

from gullyshift.app import Game
from gullyshift.config import Settings


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    parser.add_argument("--night", action="store_true")
    parser.add_argument("--rain", action="store_true")
    parser.add_argument("--close", action="store_true")
    parser.add_argument("--rear", action="store_true")
    args = parser.parse_args()
    pygame.init()
    try:
        with tempfile.TemporaryDirectory() as directory:
            game = Game(
                Settings(lighting=int(args.night), rain=args.rain),
                Path(directory) / "settings.json",
            )
            game.event_mode = 2
            game.start()
            position, tangent = game.track.sample(240)
            game.car.position = position
            game.car.heading = tangent.as_polar()[1] * 3.141592653589793 / 180
            game.car.velocity = tangent * (100 / 0.36)
            game.camera.heading = game.car.heading
            game.camera.center = game.street.point(position)
            if hasattr(game.camera, "position"):
                game.camera.position = Vector2(position)
            game.camera.mode = 2 if args.close else 1
            game.rear = args.rear
            game.race.countdown = 0
            game.race.elapsed = 2
            game.draw()
            args.output.parent.mkdir(parents=True, exist_ok=True)
            pygame.image.save(game.canvas, args.output)
    finally:
        pygame.quit()


if __name__ == "__main__":
    main()
