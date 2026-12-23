"""Measure the real city circuit update and draw path on the current machine."""

import argparse
import json
import platform
import statistics
import tempfile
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
    from gullyshift.city_scene import THEMES
    from gullyshift.config import HIGH, Settings
    from gullyshift.physics import STEP
    from gullyshift.session import Driver

    pygame.display.init()
    pygame.font.init()
    rows = []
    try:
        with tempfile.TemporaryDirectory() as tmp:
            for quality, lighting, rain in ((HIGH, 0, False), (HIGH, 1, True)):
                game = Game(
                    Settings(quality=quality, lighting=lighting, rain=rain, volume=0),
                    Path(tmp) / "settings.json",
                )
                for i, track in enumerate(game.tracks):
                    if track.id not in THEMES:
                        continue
                    game.event_track = i
                    game.event_mode = 0
                    game.start()
                    game.race.countdown = 0
                    game.camera.mode = 2
                    driver = Driver(game.car, 0, 145)

                    def frame(game=game):
                        nonlocal driver
                        if game.screen != "drive":
                            game.start()
                            game.race.countdown = 0
                            game.camera.mode = 2
                            driver = Driver(game.car, 0, 145)
                        controls = driver.drive_input(game.track, game.session.vehicles, STEP)
                        game.update(1 / 60, controls)
                        game.draw()

                    for _ in range(60):
                        frame()
                    times = []
                    for _ in range(args.frames):
                        start = time.perf_counter()
                        frame()
                        times.append((time.perf_counter() - start) * 1000)
                    ordered = sorted(times)
                    rows.append(
                        {
                            "track": track.id,
                            "resolution": [1280, 720],
                            "quality": "High",
                            "weather": "Night rain" if rain else "Day dry",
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
        "conditions": f"60 warmup, {args.frames} uncapped frames, camera 2, 3 rivals, 4 traffic",
        "results": rows,
    }
    output = json.dumps(report, indent=2)
    print(output)
    if args.output:
        args.output.write_text(output + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
