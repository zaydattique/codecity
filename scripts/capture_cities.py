"""Capture real game frames on each Pakistan circuit."""

import argparse
import os
import tempfile
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame

from gullyshift.app import Game
from gullyshift.city_scene import THEMES
from gullyshift.config import Settings
from gullyshift.physics import STEP
from gullyshift.session import Driver


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("directory", type=Path)
    parser.add_argument("--night-rain", action="store_true")
    args = parser.parse_args()
    args.directory.mkdir(parents=True, exist_ok=True)
    pygame.init()
    try:
        with tempfile.TemporaryDirectory() as tmp:
            game = Game(
                Settings(volume=0, lighting=int(args.night_rain), rain=args.night_rain),
                Path(tmp) / "settings.json",
            )
            game.event_mode = 2
            for index, track in enumerate(game.tracks):
                if track.id not in THEMES:
                    continue
                game.event_track = index
                game.start()
                fraction = {
                    "canal_ring": 0.10,
                    "karachi_seafront": 0.17,
                    "islamabad_margalla": 0.15,
                    "murree_hill": 0.26,
                }[track.id]
                game.race.countdown = 0
                driver = Driver(game.car, 0, 120)
                for frame in range(60 * 100):
                    controls = driver.drive_input(track, [], STEP)
                    game.update(1 / 60, controls)
                    if (
                        frame % 10 == 0
                        and track.progress(game.car.position) >= track.length * fraction
                    ):
                        break
                    if game.screen != "drive":
                        raise RuntimeError(f"Capture failed while driving {track.id}")
                else:
                    raise RuntimeError(f"Capture timed out on {track.id}")
                game.draw()
                pygame.image.save(
                    game.canvas,
                    args.directory / f"{track.id}{'-night-rain' if args.night_rain else ''}.png",
                )
    finally:
        pygame.quit()


if __name__ == "__main__":
    main()
