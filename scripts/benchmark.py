"""Measure the actual game update and draw path without a frame cap."""

import argparse
import json
import platform
import statistics
import time
from pathlib import Path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--frames", type=int, default=300)
    parser.add_argument("--headless", action="store_true")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if args.frames < 30:
        parser.error("--frames must be at least 30")
    if args.headless:
        parser.error("This benchmark requires a hardware OpenGL window")
    import pygame

    from gullyshift.app import Game
    from gullyshift.config import HIGH, Settings
    from gullyshift.physics import STEP
    from gullyshift.session import Driver

    pygame.display.init()
    pygame.font.init()
    results = []
    try:
        for quality in (HIGH,):
            for resolution in (0, 1):
                game = Game(Settings(resolution, quality, 0), Path("unused-settings.json"))
                for mode in (2, 1):
                    game.start()
                    game.race.countdown = 0
                    game.camera.mode = mode
                    driver = Driver(game.car, 0, 145)

                    def frame_step(game=game, mode=mode):
                        nonlocal driver
                        if game.screen != "drive":
                            game.start()
                            game.race.countdown = 0
                            game.camera.mode = mode
                            driver = Driver(game.car, 0, 145)
                        controls = driver.drive_input(game.track, game.session.vehicles, STEP)
                        game.update(1 / 60, controls)
                        game.draw()

                    for _ in range(60):
                        frame_step()
                    times = []
                    for _ in range(args.frames):
                        start = time.perf_counter()
                        frame_step()
                        times.append((time.perf_counter() - start) * 1000)
                    ordered = sorted(times)
                    results.append(
                        {
                            "resolution": [game.window.get_width(), game.window.get_height()],
                            "quality": "High",
                            "camera": game.camera.MODES[mode],
                            "frames": args.frames,
                            "fps": round(1000 / statistics.mean(times), 2),
                            "median_ms": round(statistics.median(times), 3),
                            "p95_ms": round(ordered[round(0.95 * (len(ordered) - 1))], 3),
                        }
                    )
                game.gpu.release()
                pygame.display.quit()
                pygame.display.init()
    finally:
        pygame.quit()
    cpu = platform.processor()
    cpuinfo = Path("/proc/cpuinfo")
    if cpuinfo.exists():
        cpu = next(
            (
                line.split(":", 1)[1].strip()
                for line in cpuinfo.read_text().splitlines()
                if line.startswith("model name")
            ),
            cpu,
        )
    report = {
        "platform": platform.platform(),
        "cpu": cpu or "unknown",
        "python": platform.python_version(),
        "pygame": pygame.version.ver,
        "video": "window",
        "conditions": (
            "Canal Ring circuit with 3 rivals and 4 traffic cars, route-following test driver, "
            "60 warmup frames, uncapped update and draw, no vsync requested"
        ),
        "results": results,
    }
    output = json.dumps(report, indent=2)
    print(output)
    if args.output:
        args.output.write_text(output + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
