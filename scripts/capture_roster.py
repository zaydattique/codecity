"""Capture every angle through the game's actual garage and chase renderer."""

import argparse
import math
import tempfile
from pathlib import Path

from verify_upgrade import Settings, capture, game_for, start, step

from gullyshift.garage import Build


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("directory", type=Path)
    out = parser.parse_args().directory
    out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        game = game_for(Path(tmp) / "settings.json", "opengl", Settings(resolution=1, volume=0))
        try:
            for spec in game.catalog:
                game.profile.builds[spec.id] = Build()
                game.profile.active = spec.id
                game.screen = "menu"
                game.selected = 1
                game.activate()
                for angle, name in (
                    (0.55, "angle"),
                    (0, "rear"),
                    (math.pi / 2, "side"),
                    (math.pi, "front"),
                ):
                    game.garage.angle = angle
                    capture(game, out / f"{spec.body}{name}.png")
                driver = start(game, "canal_ring")
                for _ in range(180):
                    step(game, driver)
                capture(game, out / f"{spec.body}drive.png")
        finally:
            game.gpu.release()


if __name__ == "__main__":
    main()
