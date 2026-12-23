"""Measure the editor and a real custom-track test drive."""

import argparse
import json
import platform
import statistics
import tempfile
import time
from pathlib import Path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--headless", action="store_true")
    parser.add_argument("--frames", type=int, default=300)
    args = parser.parse_args()
    if args.frames < 30:
        parser.error("--frames must be at least 30")
    if args.headless:
        parser.error("This benchmark requires a hardware OpenGL window")

    import pygame
    from pygame import Vector2

    from gullyshift.app import Game
    from gullyshift.config import Settings
    from gullyshift.physics import STEP
    from gullyshift.session import Driver
    from gullyshift.studio_ui import TOOLS

    pygame.display.init()
    pygame.font.init()
    results = []
    temporary = tempfile.TemporaryDirectory(prefix="gullyshift-studio-bench-")
    try:
        for resolution in (0, 1):
            game = Game(
                Settings(resolution, volume=0),
                Path(temporary.name) / str(resolution) / "settings.json",
            )
            game.selected = 4
            game.activate()
            studio = game.studio
            studio.tool = TOOLS.index("Curve")
            for x, y in (
                (320, 320),
                (1120, 320),
                (1440, 320),
                (1440, 1120),
                (1120, 1120),
                (320, 1120),
            ):
                studio.place(Vector2(x, y))
            studio.tool = TOOLS.index("Checkpoint")
            for x, y in ((1120, 320), (1120, 1120)):
                studio.place(Vector2(x, y))
            studio.tool = TOOLS.index("Market")
            for x in range(400, 1361, 80):
                for y in (480, 960):
                    studio.place(Vector2(x, y))
            for screen in ("Studio", "Test Drive"):
                driver = None
                if screen == "Test Drive":
                    game.studio_result(studio.action("Test Drive"))
                    game.race.countdown = 0
                    driver = Driver(game.car, 0, 75)
                times = []
                for frame in range(60 + args.frames):
                    start = time.perf_counter()
                    if driver:
                        controls = driver.drive_input(game.track, [], STEP)
                        game.update(1 / 60, controls)
                    game.draw()
                    if frame >= 60:
                        times.append((time.perf_counter() - start) * 1000)
                results.append(
                    {
                        "resolution": game.window.get_size(),
                        "screen": screen,
                        "fps": round(1000 / statistics.mean(times), 2),
                        "median_ms": round(statistics.median(times), 3),
                        "p95_ms": round(sorted(times)[round(0.95 * (len(times) - 1))], 3),
                    }
                )
            game.gpu.release()
            pygame.display.quit()
            pygame.display.init()
    finally:
        pygame.quit()
        temporary.cleanup()
    print(
        json.dumps(
            {
                "platform": platform.platform(),
                "python": platform.python_version(),
                "pygame": pygame.version.ver,
                "video": "window",
                "conditions": f"High quality, 26 markets, 60 warmup, {args.frames} frames",
                "results": results,
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
