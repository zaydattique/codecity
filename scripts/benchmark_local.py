"""Measure split-screen racing in day and wet night conditions."""

import argparse
import json
import platform
import statistics
import time
from pathlib import Path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--headless", action="store_true")
    parser.add_argument("--frames", type=int, default=300)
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
                for wet_night in (False, True):
                    game = Game(
                        Settings(resolution, quality, 0, int(wet_night), wet_night),
                        Path.home() / ".gully-bench-unused/settings.json",
                    )
                    game.event_mode = 3
                    game.start()
                    for race in game.session.races:
                        race.countdown = 0
                    drivers = [
                        Driver(c, lane, pace)
                        for c, lane, pace in zip(
                            game.session.cars, (25, -25), (130, 120), strict=True
                        )
                    ]
                    for mode in (2, 1):
                        for camera in game.local_cameras:
                            camera.mode = mode
                        times = []
                        for frame in range(60 + args.frames):
                            start = time.perf_counter()
                            inputs = [
                                driver.drive_input(game.track, [game.session.cars[1 - i]], STEP)
                                for i, driver in enumerate(drivers)
                            ]
                            game.update(1 / 60, *inputs)
                            game.draw()
                            if frame >= 60:
                                times.append((time.perf_counter() - start) * 1000)
                        results.append(
                            {
                                "resolution": game.window.get_size(),
                                "quality": "High",
                                "weather": "Night rain" if wet_night else "Day dry",
                                "camera": game.camera.MODES[mode],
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
    cpu = platform.processor()
    if Path("/proc/cpuinfo").exists():
        cpu = next(
            (
                line.split(":", 1)[1].strip()
                for line in Path("/proc/cpuinfo").read_text().splitlines()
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
        "conditions": f"Two drivers, 60 warmup, {args.frames} uncapped frames",
        "results": results,
    }
    output = json.dumps(report, indent=2)
    print(output)
    if args.output:
        args.output.write_text(output + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
